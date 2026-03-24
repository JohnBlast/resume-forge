"""Tests for baseline resume API — profile upload + application comparison."""

from __future__ import annotations

from io import BytesIO

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def docx_bytes():
    from docx import Document

    doc = Document()
    doc.add_paragraph("Senior Engineer with 8 years experience")
    doc.add_paragraph("Managed cross-functional teams of 12 people")
    buf = BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf.read()


def _ensure_profile(client: TestClient) -> None:
    r = client.get("/api/profile")
    if r.status_code != 200 or r.json() is None:
        client.post("/api/profile", json={"full_name": "Baseline Route User"})


class TestProfileBaselineRoutes:
    """Upload / delete global baseline on profile."""

    def test_upload_profile_baseline(self, client: TestClient, docx_bytes: bytes):
        _ensure_profile(client)
        resp = client.post(
            "/api/profile/baseline",
            files={
                "file": (
                    "resume.docx",
                    docx_bytes,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["original_filename"] == "resume.docx"
        assert len(data["extracted_text_preview"]) > 0

    def test_profile_includes_baseline_filename(self, client: TestClient, docx_bytes: bytes):
        _ensure_profile(client)
        client.post(
            "/api/profile/baseline",
            files={
                "file": (
                    "resume.docx",
                    docx_bytes,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
        )
        resp = client.get("/api/profile")
        assert resp.status_code == 200
        assert resp.json()["baseline_original_filename"] == "resume.docx"

    def test_delete_profile_baseline(self, client: TestClient, docx_bytes: bytes):
        _ensure_profile(client)
        client.post(
            "/api/profile/baseline",
            files={
                "file": (
                    "resume.docx",
                    docx_bytes,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
        )
        resp = client.delete("/api/profile/baseline")
        assert resp.status_code == 204

        resp = client.get("/api/profile")
        assert resp.json().get("baseline_original_filename") in (None, "")

    def test_upload_unsupported_format(self, client: TestClient):
        _ensure_profile(client)
        resp = client.post(
            "/api/profile/baseline",
            files={"file": ("resume.txt", b"plain text", "text/plain")},
        )
        assert resp.status_code == 400

    def test_upload_replaces_existing(self, client: TestClient, docx_bytes: bytes):
        _ensure_profile(client)
        client.post(
            "/api/profile/baseline",
            files={
                "file": (
                    "v1.docx",
                    docx_bytes,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
        )
        client.post(
            "/api/profile/baseline",
            files={
                "file": (
                    "v2.docx",
                    docx_bytes,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
        )
        resp = client.get("/api/profile")
        assert resp.json()["baseline_original_filename"] == "v2.docx"

    def test_upload_file_too_large(self, client: TestClient):
        _ensure_profile(client)
        large_content = b"x" * (10 * 1024 * 1024 + 1)
        resp = client.post(
            "/api/profile/baseline",
            files={
                "file": (
                    "big.docx",
                    large_content,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
        )
        assert resp.status_code == 400
        assert "too large" in resp.json()["detail"].lower()


class TestBaselineComparisonRoute:
    """POST /baseline-comparison — requires baseline mode + JD (may return 400 without setup)."""

    def test_comparison_requires_baseline_flow(self, client: TestClient, test_application_id: str, test_version_id: str):
        resp = client.post(
            f"/api/applications/{test_application_id}/versions/{test_version_id}/baseline-comparison"
        )
        assert resp.status_code == 400
        detail = (resp.json().get("detail") or "").lower()
        assert "baseline" in detail or "job description" in detail or "comparison" in detail


