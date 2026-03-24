"""Regression tests for baseline resume reference + HR review flows."""

from __future__ import annotations

from io import BytesIO

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def docx_bytes():
    from docx import Document

    doc = Document()
    doc.add_paragraph("Senior Engineer with 8 years experience")
    buf = BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf.read()


class TestBaselineRegression:
    """Ensure baseline feature does not break existing flows."""

    def test_application_model_has_baseline_hr_report(self):
        from app.models.application import Application

        assert "baseline_hr_report" in Application.__table__.columns

    def test_application_has_comparison_snapshot_column(self):
        from app.models.application import Application

        assert "baseline_comparison_snapshot" in Application.__table__.columns

    def test_application_has_selected_resume_source_column(self):
        from app.models.application import Application

        assert "selected_resume_source" in Application.__table__.columns

    def test_generation_without_baseline(self, client: TestClient, test_application_id: str):
        resp = client.post(
            f"/api/applications/{test_application_id}/generate",
            json={
                "jd_text": "We are looking for a senior software engineer with Python and React experience. "
                "5+ years required. Must have experience with distributed systems.",
            },
        )
        assert resp.status_code in (200, 400, 502)

    def test_hr_review_without_baseline(self, client: TestClient, test_application_id: str, test_version_id: str):
        resp = client.post(
            f"/api/applications/{test_application_id}/versions/{test_version_id}/review"
        )
        assert resp.status_code != 500

    def test_ats_score_without_baseline(self, client: TestClient, test_application_id: str, test_version_id: str):
        resp = client.get(
            f"/api/applications/{test_application_id}/versions/{test_version_id}/ats-score"
        )
        assert resp.status_code in (200, 400)

    def test_application_list_unaffected(self, client: TestClient):
        resp = client.get("/api/applications")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    def test_application_delete_keeps_profile_baseline(self, client: TestClient, docx_bytes: bytes):
        r = client.get("/api/profile")
        if r.status_code != 200 or r.json() is None:
            client.post("/api/profile", json={"full_name": "Regression User"})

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

        resp = client.post(
            "/api/applications",
            json={"company_name": "Test Corp", "role_title": "Engineer"},
        )
        assert resp.status_code == 200
        app_id = resp.json()["application_id"]

        resp = client.delete(f"/api/applications/{app_id}")
        assert resp.status_code == 204

        resp = client.get("/api/profile")
        assert resp.status_code == 200
        assert resp.json().get("baseline_original_filename") == "resume.docx"

    def test_checker_still_works(self, client: TestClient, test_application_id: str, test_version_id: str):
        resp = client.post(
            f"/api/applications/{test_application_id}/versions/{test_version_id}/check"
        )
        assert resp.status_code != 500

    def test_consistency_check_still_works(self, client: TestClient, test_application_id: str, test_version_id: str):
        resp = client.post(
            f"/api/applications/{test_application_id}/versions/{test_version_id}/consistency-check"
        )
        assert resp.status_code != 500

    def test_export_preview_still_works(self, client: TestClient, test_application_id: str, test_version_id: str):
        resp = client.get(
            f"/api/applications/{test_application_id}/versions/{test_version_id}/export-preview"
        )
        assert resp.status_code != 500

    def test_health_endpoint(self, client: TestClient):
        resp = client.get("/health")
        assert resp.status_code == 200
