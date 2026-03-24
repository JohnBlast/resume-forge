"""Tests for Google Docs export API."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.schemas.export import ExportToDocsResponse


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def _seed_profile_bullet_app_version(client: TestClient) -> tuple[str, str]:
    r = client.get("/api/profile")
    if r.status_code != 200 or r.json() is None:
        client.post("/api/profile", json={"full_name": "Export Test User"})
    r = client.post(
        "/api/bullet-bank",
        json={
            "company": "Co",
            "job_title": "Eng",
            "start_month": 1,
            "start_year": 2020,
            "bullet_text": "Built things.",
            "early_career": False,
        },
    )
    assert r.status_code == 200, r.text
    bullet_id = r.json()["bullet_id"]
    r = client.post(
        "/api/applications",
        json={"company_name": "Acme", "role_title": "PM"},
    )
    assert r.status_code == 200, r.text
    app_id = r.json()["application_id"]
    r = client.post(
        f"/api/applications/{app_id}/versions",
        json={
            "summary_text": "Summary line",
            "selected_bullets": [
                {
                    "source_bullet_id": bullet_id,
                    "role_company": "Co",
                    "role_title": "Eng",
                    "date_range": "2020–Present",
                    "original_text": "Built things.",
                    "rewritten_text": "Built amazing things.",
                    "display_mode": "expanded",
                    "sort_order": 0,
                }
            ],
            "competencies": [],
        },
    )
    assert r.status_code == 200, r.text
    version_id = r.json()["version_id"]
    return app_id, version_id


def test_export_preview_returns_html(client: TestClient) -> None:
    app_id, version_id = _seed_profile_bullet_app_version(client)
    r = client.get(f"/api/applications/{app_id}/versions/{version_id}/export-preview")
    assert r.status_code == 200
    assert "text/html" in r.headers.get("content-type", "")
    body = r.text
    assert "Professional summary" in body
    assert "Built amazing things" in body or "Built things" in body


def test_export_preview_document_title_uses_custom_template(client: TestClient) -> None:
    """HTML <title> reflects profile.export_doc_title_template and application role."""
    r = client.get("/api/profile")
    if r.status_code != 200 or r.json() is None:
        client.post("/api/profile", json={"full_name": "John Herrera"})
    r = client.put(
        "/api/profile",
        json={
            "full_name": "John Herrera",
            "export_doc_title_template": "<FirstName_LastName>_Resume (<JobRole>)",
        },
    )
    assert r.status_code == 200, r.text
    try:
        app_id, version_id = _seed_profile_bullet_app_version(client)
        r = client.get(f"/api/applications/{app_id}/versions/{version_id}/export-preview")
        assert r.status_code == 200
        # _seed uses company Acme, role PM
        assert "<title>JOHN_HERRERA_Resume (PM)</title>" in r.text
    finally:
        client.put("/api/profile", json={"export_doc_title_template": None})


def test_export_preview_includes_early_careers_when_enabled(client: TestClient) -> None:
    """Export preview HTML must include Early Careers section when include_early_careers is true."""
    r = client.get("/api/profile")
    if r.status_code != 200 or r.json() is None:
        client.post("/api/profile", json={"full_name": "Export Early Careers Test"})
    r = client.post(
        "/api/bullet-bank",
        json={
            "company": "MainCo",
            "job_title": "Engineer",
            "start_month": 1,
            "start_year": 2022,
            "bullet_text": "Main role work.",
            "early_career": False,
        },
    )
    assert r.status_code == 200, r.text
    main_bullet_id = r.json()["bullet_id"]
    r = client.post(
        "/api/bullet-bank",
        json={
            "company": "OldCo",
            "job_title": "Intern",
            "start_month": 6,
            "start_year": 2016,
            "bullet_text": "Early career achievement.",
            "early_career": True,
        },
    )
    assert r.status_code == 200, r.text
    early_bullet_id = r.json()["bullet_id"]
    r = client.post(
        "/api/applications",
        json={"company_name": "Target", "role_title": "PM"},
    )
    assert r.status_code == 200, r.text
    app_id = r.json()["application_id"]
    r = client.put(
        f"/api/applications/{app_id}",
        json={"include_early_careers": True},
    )
    assert r.status_code == 200, r.text
    r = client.post(
        f"/api/applications/{app_id}/versions",
        json={
            "summary_text": "Summary",
            "selected_bullets": [
                {
                    "source_bullet_id": main_bullet_id,
                    "role_company": "MainCo",
                    "role_title": "Engineer",
                    "date_range": "2022–Present",
                    "original_text": "Main role work.",
                    "rewritten_text": "Main role work.",
                    "display_mode": "expanded",
                    "sort_order": 0,
                },
                {
                    "source_bullet_id": early_bullet_id,
                    "role_company": "OldCo",
                    "role_title": "Intern",
                    "date_range": "2016–2018",
                    "original_text": "Early career achievement.",
                    "rewritten_text": "Early career achievement.",
                    "display_mode": "expanded",
                    "sort_order": 1,
                },
            ],
            "competencies": [],
        },
    )
    assert r.status_code == 200, r.text
    version_id = r.json()["version_id"]
    r = client.get(
        f"/api/applications/{app_id}/versions/{version_id}/export-preview"
    )
    assert r.status_code == 200
    body = r.text
    assert "Early Careers" in body
    assert "Early career achievement" in body
    assert "MainCo" in body or "Professional experience" in body


def test_export_preview_skills_fill_shows_competencies(client: TestClient) -> None:
    r = client.get("/api/profile")
    if r.status_code != 200 or r.json() is None:
        client.post("/api/profile", json={"full_name": "Export Test User Skills"})
    r = client.post(
        "/api/bullet-bank",
        json={
            "company": "Co",
            "job_title": "Eng",
            "start_month": 1,
            "start_year": 2020,
            "bullet_text": "Built things.",
            "early_career": False,
        },
    )
    assert r.status_code == 200, r.text
    bullet_id = r.json()["bullet_id"]
    r = client.post(
        "/api/applications",
        json={"company_name": "Acme", "role_title": "PM"},
    )
    assert r.status_code == 200, r.text
    app_id = r.json()["application_id"]
    r = client.post(
        f"/api/applications/{app_id}/versions",
        json={
            "summary_text": "Summary line",
            "selected_bullets": [
                {
                    "source_bullet_id": bullet_id,
                    "role_company": "Co",
                    "role_title": "Eng",
                    "date_range": "2020–Present",
                    "original_text": "Built things.",
                    "rewritten_text": "Built amazing things.",
                    "display_mode": "expanded",
                    "sort_order": 0,
                }
            ],
            "competencies": [
                {"category": "Languages", "skills": ["Python"], "omitted": False},
            ],
        },
    )
    assert r.status_code == 200, r.text
    version_id = r.json()["version_id"]
    r_keep = client.get(
        f"/api/applications/{app_id}/versions/{version_id}/export-preview?skills_mode=keep"
    )
    assert r_keep.status_code == 200
    assert "Skills &amp; competencies" in r_keep.text
    assert "Python" not in r_keep.text
    r_fill = client.get(
        f"/api/applications/{app_id}/versions/{version_id}/export-preview?skills_mode=fill"
    )
    assert r_fill.status_code == 200
    assert "Skills &amp; competencies" in r_fill.text
    assert "Python" in r_fill.text


def test_export_preview_not_found(client: TestClient) -> None:
    r = client.get("/api/applications/app_deadbeef0000/versions/ver_cafebabecafe/export-preview")
    assert r.status_code == 404


def test_export_version_not_found(client: TestClient) -> None:
    """Expect 404 when application/version ids are well-formed but not in DB."""
    r = client.post(
        "/api/applications/app_deadbeef0000/versions/ver_cafebabecafe/export-to-docs",
    )
    assert r.status_code == 404


def test_export_happy_path_mocked(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_export(*args, **kwargs):
        return ExportToDocsResponse(
            doc_url="https://docs.google.com/document/d/abc/edit",
            document_id="abc",
        )

    monkeypatch.setattr("app.routes.export.export_version_to_google_docs", fake_export)
    r = client.post(
        "/api/applications/any-app/versions/any-ver/export-to-docs",
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["document_id"] == "abc"
    assert "docs.google.com" in data["doc_url"]


def test_export_no_google_connection(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.providers import google_docs_provider as gdocs

    monkeypatch.setattr(gdocs, "load_credentials", lambda _s: None)
    app_id, version_id = _seed_profile_bullet_app_version(client)
    r = client.post(f"/api/applications/{app_id}/versions/{version_id}/export-to-docs")
    assert r.status_code == 400
    assert "google" in r.json()["detail"].lower()


def test_export_no_bullets(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.providers import google_docs_provider as gdocs

    fake_creds = MagicMock()
    fake_creds.valid = True
    monkeypatch.setattr(gdocs, "load_credentials", lambda _s: fake_creds)

    r = client.get("/api/profile")
    if r.status_code != 200 or r.json() is None:
        client.post("/api/profile", json={"full_name": "Export Test User 2"})
    r = client.post(
        "/api/applications",
        json={"company_name": "EmptyCo", "role_title": "X"},
    )
    app_id = r.json()["application_id"]
    r = client.post(
        f"/api/applications/{app_id}/versions",
        json={
            "summary_text": "S",
            "selected_bullets": [],
            "competencies": [],
        },
    )
    version_id = r.json()["version_id"]
    r = client.post(f"/api/applications/{app_id}/versions/{version_id}/export-to-docs")
    assert r.status_code == 400
    assert "bullet" in r.json()["detail"].lower()
