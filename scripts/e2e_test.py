#!/usr/bin/env python3
"""
E2E Test Suite — ResumeForge

TEST MANIFEST:
- Profile CRUD .............. test_profile_*
- Bullet Bank CRUD+Import ... test_bullet_bank_*
- Skills Bank CRUD .......... test_skills_bank_*
- Skills Suggestions ........ test_skills_suggestions_*
- Few-Shot CRUD+Defaults .... test_few_shot_*
- Application Lifecycle ..... test_application_*
- Model Config .............. test_model_config_*
- Static Prompt ............. test_static_prompt_*
- Google export ............. test_export_*
- Profile export doc title .. test_profile_export_doc_title_template_roundtrip
- Export preview + Early Careers ... test_export_preview_early_careers_*
- Export preview strong tags ....... test_export_preview_preserves_strong_tags_*
- Export preview summary <p> strip . test_export_preview_strips_p_tags_from_summary
- Application update (include_early_careers) ... test_application_update_export_settings_*
- Version compare ........... test_versions_compare_*
- Version revert ............ test_versions_revert_*
- ATS score ................. test_ats_score_*
- Dismiss checker flag ...... test_dismiss_checker_flag_*
- Add bullet from gap ....... test_add_bullet_from_gap_*
- Model config reset ....... test_model_config_reset_*
- Application reorder ...... test_application_reorder_*
- Bullet bank import ....... test_bullet_bank_import_csv_*
- Few-shot CRUD ............. test_few_shot_crud_*

Run with: cd backend && python -m pytest ../scripts/e2e_test.py -v
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

# Ensure backend app is importable
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_BACKEND_ROOT = _PROJECT_ROOT / "backend"
sys.path.insert(0, str(_BACKEND_ROOT))
os.chdir(_BACKEND_ROOT)

# Run tests against an isolated temporary DB so E2E never mutates the user's live data.
_tmp_db = Path(tempfile.gettempdir()) / f"resumeforge_e2e_{os.getpid()}.db"
if _tmp_db.exists():
    _tmp_db.unlink()
_source_db = _PROJECT_ROOT / "data" / "resumeforge.db"
if not _source_db.exists():
    _source_db = _BACKEND_ROOT / "data" / "resumeforge.db"
if _source_db.exists():
    shutil.copy2(_source_db, _tmp_db)
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_tmp_db.as_posix()}"

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200


def test_config():
    r = client.get("/api/config")
    assert r.status_code == 200


def test_profile_create_get_update():
    """Profile: create, get, update."""
    r = client.get("/api/profile")
    assert r.status_code == 200
    if r.json() is not None:
        r = client.put("/api/profile", json={"full_name": "E2E Test User"})
        assert r.status_code == 200
    else:
        r = client.post("/api/profile", json={"full_name": "E2E Test User"})
        assert r.status_code == 200, r.text

    r = client.get("/api/profile")
    assert r.status_code == 200
    data = r.json()
    assert data["full_name"] == "E2E Test User"
    assert "profile_id" in data

    r = client.put("/api/profile", json={"location": "London, UK"})
    assert r.status_code == 200
    assert r.json()["location"] == "London, UK"


def test_application_create_list_get():
    """Application: create, list, get."""
    # Ensure profile exists
    r = client.get("/api/profile")
    if r.status_code != 200 or r.json() is None:
        client.post("/api/profile", json={"full_name": "E2E Test"})

    r = client.post(
        "/api/applications",
        json={"company_name": "Acme Corp", "role_title": "Senior PM"},
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["company_name"] == "Acme Corp"
    assert data["role_title"] == "Senior PM"
    app_id = data["application_id"]

    r = client.get("/api/applications")
    assert r.status_code == 200
    apps = r.json()
    assert len(apps) >= 1
    assert any(a["application_id"] == app_id for a in apps)

    r = client.get(f"/api/applications/{app_id}")
    assert r.status_code == 200
    assert r.json()["application_id"] == app_id

    r = client.get(f"/api/applications/{app_id}/llm-usage")
    assert r.status_code == 200
    lu = r.json()
    assert lu["application_id"] == app_id
    assert "total_calls" in lu and "events" in lu


def test_bullet_bank():
    """Bullet bank: create, list, get."""
    r = client.get("/api/profile")
    if r.status_code != 200 or r.json() is None:
        client.post("/api/profile", json={"full_name": "E2E Test"})

    r = client.post(
        "/api/bullet-bank",
        json={
            "company": "TestCo",
            "job_title": "PM",
            "start_month": 3,
            "start_year": 2020,
            "bullet_text": "Shipped a great product.",
            "early_career": False,
        },
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["company"] == "TestCo"
    bullet_id = data["bullet_id"]

    r = client.get("/api/bullet-bank")
    assert r.status_code == 200
    bullets = r.json()
    assert len(bullets) >= 1
    assert any(b["bullet_id"] == bullet_id for b in bullets)

    r = client.get(f"/api/bullet-bank/{bullet_id}")
    assert r.status_code == 200
    assert r.json()["bullet_id"] == bullet_id


def test_skills_bank():
    """Skills bank: create, list, get."""
    r = client.get("/api/profile")
    if r.status_code != 200 or r.json() is None:
        client.post("/api/profile", json={"full_name": "E2E Test"})

    r = client.post(
        "/api/skills-bank",
        json={"skill_name": "Product Strategy", "category": "Leadership"},
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["skill_name"] == "Product Strategy"
    skill_id = data["skill_id"]

    r = client.get("/api/skills-bank")
    assert r.status_code == 200
    skills = r.json()
    assert len(skills) >= 1
    assert any(s["skill_id"] == skill_id for s in skills)

    r = client.get(f"/api/skills-bank/{skill_id}")
    assert r.status_code == 200
    assert r.json()["skill_id"] == skill_id


def test_few_shot():
    """Few-shot examples: list (after profile created)."""
    r = client.get("/api/profile")
    if r.status_code != 200 or r.json() is None:
        client.post("/api/profile", json={"full_name": "E2E Test"})

    r = client.get("/api/few-shot-examples")
    assert r.status_code == 200
    # Profile creation seeds default examples
    assert isinstance(r.json(), list)


def test_versions_flow():
    """Create app, list versions (empty), then manual save."""
    r = client.get("/api/profile")
    if r.status_code != 200 or r.json() is None:
        client.post("/api/profile", json={"full_name": "E2E Test"})

    r = client.post(
        "/api/applications",
        json={"company_name": "VersionCo", "role_title": "PM"},
    )
    assert r.status_code == 200
    app_id = r.json()["application_id"]

    r = client.get(f"/api/applications/{app_id}/versions")
    assert r.status_code == 200
    assert r.json() == []

    r = client.post(
        f"/api/applications/{app_id}/versions",
        json={
            "summary_text": "Test summary",
            "selected_bullets": [],
            "competencies": [],
        },
    )
    assert r.status_code == 200
    v = r.json()
    assert "version_id" in v
    assert v["trigger"] in ("manual", "manual_save")

    r = client.get(f"/api/applications/{app_id}/versions")
    assert r.status_code == 200
    assert len(r.json()) == 1


def test_application_archive():
    """Application: archive, unarchive, list with archived filter."""
    r = client.get("/api/profile")
    if r.status_code != 200 or r.json() is None:
        client.post("/api/profile", json={"full_name": "E2E Test"})

    r = client.post(
        "/api/applications",
        json={"company_name": "ArchiveCo", "role_title": "PM"},
    )
    assert r.status_code == 200
    app_id = r.json()["application_id"]

    r = client.get("/api/applications")
    assert r.status_code == 200
    apps = r.json()
    assert any(a["application_id"] == app_id for a in apps)

    r = client.put(f"/api/applications/{app_id}", json={"is_archived": True})
    assert r.status_code == 200
    assert r.json()["is_archived"] is True

    r = client.get("/api/applications")
    assert r.status_code == 200
    apps = r.json()
    assert not any(a["application_id"] == app_id for a in apps)

    r = client.get("/api/applications?archived=true")
    assert r.status_code == 200
    apps = r.json()
    assert any(a["application_id"] == app_id for a in apps)

    r = client.put(f"/api/applications/{app_id}", json={"is_archived": False})
    assert r.status_code == 200
    assert r.json()["is_archived"] is False


def test_application_delete():
    """Application: delete."""
    r = client.post(
        "/api/applications",
        json={"company_name": "DeleteCo", "role_title": "PM"},
    )
    assert r.status_code == 200
    app_id = r.json()["application_id"]

    r = client.delete(f"/api/applications/{app_id}")
    assert r.status_code == 204

    r = client.get(f"/api/applications/{app_id}")
    assert r.status_code == 404


def test_model_config_get():
    """Model config: get defaults."""
    r = client.get("/api/model-config")
    assert r.status_code == 200
    data = r.json()
    assert "generation" in data
    assert "checker" in data
    assert "reviewer" in data
    assert "bullet_improvement" in data
    for task, cfg in data.items():
        assert "provider" in cfg
        assert "model" in cfg
        assert "temperature" in cfg
        assert "max_tokens" in cfg


def test_model_config_update():
    """Model config: update generation task."""
    r = client.get("/api/profile")
    if r.status_code != 200 or r.json() is None:
        client.post("/api/profile", json={"full_name": "E2E Test"})

    r = client.put(
        "/api/model-config/generation",
        json={"temperature": 0.5},
    )
    assert r.status_code == 200
    assert r.json()["temperature"] == 0.5

    r = client.put(
        "/api/model-config/generation",
        json={"temperature": 0.3},
    )
    assert r.status_code == 200
    assert r.json()["temperature"] == 0.3


def test_skills_suggestions():
    """Skills suggestions: returns categories, excludes existing."""
    r = client.get("/api/profile")
    if r.status_code != 200 or r.json() is None:
        client.post("/api/profile", json={"full_name": "E2E Test"})

    r = client.get("/api/skills-bank/suggestions")
    assert r.status_code == 200
    data = r.json()
    assert isinstance(data, dict)
    for cat, skills in data.items():
        assert isinstance(skills, list)
        assert all(isinstance(s, str) for s in skills)

    client.post(
        "/api/skills-bank",
        json={"skill_name": "Python", "category": "Technical Skills"},
    )
    r = client.get("/api/skills-bank/suggestions")
    assert r.status_code == 200
    tech = r.json().get("Technical Skills", [])
    assert "Python" not in tech


def test_profile_export_doc_title_template_roundtrip():
    """PUT/GET profile persists export_doc_title_template (Google Doc name template)."""
    r = client.get("/api/profile")
    if r.status_code != 200 or r.json() is None:
        client.post("/api/profile", json={"full_name": "E2E Doc Title Template"})
    tmpl = "<FirstName_LastName>_Resume (<JobRole>)"
    r = client.put("/api/profile", json={"export_doc_title_template": tmpl})
    assert r.status_code == 200, r.text
    assert r.json().get("export_doc_title_template") == tmpl
    r = client.get("/api/profile")
    assert r.status_code == 200
    assert r.json().get("export_doc_title_template") == tmpl
    r = client.put("/api/profile", json={"export_doc_title_template": None})
    assert r.status_code == 200, r.text
    assert r.json().get("export_doc_title_template") in (None, "")


def test_export_auth_status():
    """Google OAuth status endpoint shape (no credentials required)."""
    r = client.get("/api/auth/google/status")
    assert r.status_code == 200
    data = r.json()
    assert "connected" in data
    assert "credentials_file_present" in data
    assert "oauth_redirect_uri" in data
    assert "oauth_client_id" in data
    assert isinstance(data["connected"], bool)
    assert isinstance(data["credentials_file_present"], bool)
    assert isinstance(data["oauth_redirect_uri"], str)
    assert data["oauth_redirect_uri"].startswith("http")
    assert data["oauth_client_id"] is None or isinstance(data["oauth_client_id"], str)


@patch("app.services.resume_writer_service.gdocs.load_credentials", return_value=None)
def test_export_to_docs_requires_google_when_connected_mock_fails(_mock_creds):
    """
    Export returns 400 when Google token is missing but version has bullets.
    """
    r = client.get("/api/profile")
    if r.status_code != 200 or r.json() is None:
        client.post("/api/profile", json={"full_name": "E2E Google Export"})

    r = client.post(
        "/api/bullet-bank",
        json={
            "company": "E2ECo",
            "job_title": "Dev",
            "start_month": 6,
            "start_year": 2021,
            "bullet_text": "Delivered features.",
            "early_career": False,
        },
    )
    assert r.status_code == 200, r.text
    bullet_id = r.json()["bullet_id"]

    r = client.post(
        "/api/applications",
        json={"company_name": "E2E Acme", "role_title": "Engineer"},
    )
    assert r.status_code == 200, r.text
    app_id = r.json()["application_id"]

    r = client.post(
        f"/api/applications/{app_id}/versions",
        json={
            "summary_text": "E2E summary for export test.",
            "selected_bullets": [
                {
                    "source_bullet_id": bullet_id,
                    "role_company": "E2ECo",
                    "role_title": "Dev",
                    "date_range": "2021–Present",
                    "original_text": "Delivered features.",
                    "rewritten_text": "Delivered key features.",
                    "display_mode": "expanded",
                    "sort_order": 0,
                }
            ],
            "competencies": [],
        },
    )
    assert r.status_code == 200, r.text
    version_id = r.json()["version_id"]

    r = client.post(f"/api/applications/{app_id}/versions/{version_id}/export-to-docs")
    assert r.status_code == 400
    assert "google" in r.json()["detail"].lower()


def test_export_preview_early_careers_in_html():
    """Export preview HTML includes Early Careers section when enabled and early bullets selected."""
    r = client.get("/api/profile")
    if r.status_code != 200 or r.json() is None:
        client.post("/api/profile", json={"full_name": "E2E Early Careers"})
    r = client.post(
        "/api/bullet-bank",
        json={
            "company": "E2EMain",
            "job_title": "PM",
            "start_month": 1,
            "start_year": 2020,
            "bullet_text": "Main experience.",
            "early_career": False,
        },
    )
    assert r.status_code == 200, r.text
    main_id = r.json()["bullet_id"]
    r = client.post(
        "/api/bullet-bank",
        json={
            "company": "E2EEarly",
            "job_title": "Intern",
            "start_month": 6,
            "start_year": 2015,
            "bullet_text": "Early career bullet.",
            "early_career": True,
        },
    )
    assert r.status_code == 200, r.text
    early_id = r.json()["bullet_id"]
    r = client.post(
        "/api/applications",
        json={"company_name": "E2E Acme", "role_title": "PM"},
    )
    assert r.status_code == 200, r.text
    app_id = r.json()["application_id"]
    r = client.put(f"/api/applications/{app_id}", json={"include_early_careers": True})
    assert r.status_code == 200, r.text
    r = client.post(
        f"/api/applications/{app_id}/versions",
        json={
            "summary_text": "Summary.",
            "selected_bullets": [
                {
                    "source_bullet_id": main_id,
                    "role_company": "E2EMain",
                    "role_title": "PM",
                    "date_range": "2020–Present",
                    "original_text": "Main experience.",
                    "rewritten_text": "Main experience.",
                    "display_mode": "expanded",
                    "sort_order": 0,
                },
                {
                    "source_bullet_id": early_id,
                    "role_company": "E2EEarly",
                    "role_title": "Intern",
                    "date_range": "2015–2017",
                    "original_text": "Early career bullet.",
                    "rewritten_text": "Early career bullet.",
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
    html = r.text
    assert "Early Careers" in html
    assert "Early career bullet" in html


def test_export_preview_preserves_strong_tags_in_bullets():
    """Export preview HTML renders <strong> as bold, not literal tags."""
    r = client.get("/api/profile")
    if r.status_code != 200 or r.json() is None:
        client.post("/api/profile", json={"full_name": "E2E Strong Tags"})
    r = client.post(
        "/api/bullet-bank",
        json={
            "company": "StrongCo",
            "job_title": "PM",
            "start_month": 1,
            "start_year": 2022,
            "bullet_text": "Built <strong>ML-powered Bond Recommender</strong>; <strong>increased hit rate 10%</strong>.",
            "early_career": False,
        },
    )
    assert r.status_code == 200, r.text
    bullet_id = r.json()["bullet_id"]
    r = client.post(
        "/api/applications",
        json={"company_name": "E2E Acme", "role_title": "PM"},
    )
    assert r.status_code == 200, r.text
    app_id = r.json()["application_id"]
    r = client.post(
        f"/api/applications/{app_id}/versions",
        json={
            "summary_text": "Summary.",
            "selected_bullets": [
                {
                    "source_bullet_id": bullet_id,
                    "role_company": "StrongCo",
                    "role_title": "PM",
                    "date_range": "2022–Present",
                    "original_text": "Built <strong>ML-powered Bond Recommender</strong>.",
                    "rewritten_text": "Built <strong>ML-powered Bond Recommender</strong>; <strong>increased hit rate 10%</strong>.",
                    "display_mode": "expanded",
                    "sort_order": 0,
                }
            ],
            "competencies": [],
        },
    )
    assert r.status_code == 200, r.text
    version_id = r.json()["version_id"]
    r = client.get(f"/api/applications/{app_id}/versions/{version_id}/export-preview")
    assert r.status_code == 200
    html = r.text
    assert "<strong>ML-powered Bond Recommender</strong>" in html
    assert "<strong>increased hit rate 10%</strong>" in html
    assert "&lt;strong&gt;" not in html


def test_export_preview_strips_p_tags_from_summary():
    """Export preview HTML strips TipTap <p> wrappers from summary so they don't show as literal text."""
    r = client.get("/api/profile")
    if r.status_code != 200 or r.json() is None:
        client.post("/api/profile", json={"full_name": "E2E Summary HTML"})
    r = client.post(
        "/api/bullet-bank",
        json={
            "company": "SummaryHTMLCo",
            "job_title": "PM",
            "start_month": 1,
            "start_year": 2022,
            "bullet_text": "Delivered impact.",
            "early_career": False,
        },
    )
    assert r.status_code == 200, r.text
    bullet_id = r.json()["bullet_id"]
    r = client.post(
        "/api/applications",
        json={"company_name": "E2E Acme", "role_title": "PM"},
    )
    assert r.status_code == 200, r.text
    app_id = r.json()["application_id"]
    summary_with_p = "<p>Product Manager with 5+ years driving hardware and platform product strategy.</p>"
    r = client.post(
        f"/api/applications/{app_id}/versions",
        json={
            "summary_text": summary_with_p,
            "selected_bullets": [
                {
                    "source_bullet_id": bullet_id,
                    "role_company": "SummaryHTMLCo",
                    "role_title": "PM",
                    "date_range": "2022–Present",
                    "original_text": "Delivered impact.",
                    "rewritten_text": "Delivered impact.",
                    "display_mode": "expanded",
                    "sort_order": 0,
                }
            ],
            "competencies": [],
        },
    )
    assert r.status_code == 200, r.text
    version_id = r.json()["version_id"]
    r = client.get(f"/api/applications/{app_id}/versions/{version_id}/export-preview")
    assert r.status_code == 200
    html = r.text
    assert "Product Manager with 5+ years driving hardware" in html
    assert "&lt;p&gt;" not in html


def test_application_update_export_settings():
    """Application: update include_early_careers and resume_excluded_positions."""
    r = client.get("/api/profile")
    if r.status_code != 200 or r.json() is None:
        client.post("/api/profile", json={"full_name": "E2E Export Settings"})
    r = client.post(
        "/api/applications",
        json={"company_name": "ExportSettingsCo", "role_title": "Engineer"},
    )
    assert r.status_code == 200, r.text
    app_id = r.json()["application_id"]
    r = client.put(f"/api/applications/{app_id}", json={"include_early_careers": False})
    assert r.status_code == 200
    assert r.json()["include_early_careers"] is False
    r = client.put(f"/api/applications/{app_id}", json={"include_early_careers": True})
    assert r.status_code == 200
    assert r.json()["include_early_careers"] is True
    r = client.put(
        f"/api/applications/{app_id}",
        json={
            "resume_excluded_positions": [
                {"company": "ExcludedCo", "job_title": "Dev"},
            ],
        },
    )
    assert r.status_code == 200
    excl = r.json().get("resume_excluded_positions", [])
    assert len(excl) >= 1
    assert any(
        e.get("company") == "ExcludedCo" and e.get("job_title") == "Dev"
        for e in excl
    )


def test_static_prompt_regenerate():
    """Static prompt: regenerate from profile."""
    r = client.get("/api/profile")
    if r.status_code != 200 or r.json() is None:
        client.post("/api/profile", json={"full_name": "E2E Test"})

    r = client.post("/api/profile/regenerate-static-prompt")
    assert r.status_code == 200
    data = r.json()
    assert "static_prompt" in data
    assert "profile_rules" in data["static_prompt"] or "<profile_rules>" in data["static_prompt"]


def test_versions_compare():
    """Version compare: diff two versions."""
    r = client.get("/api/profile")
    if r.status_code != 200 or r.json() is None:
        client.post("/api/profile", json={"full_name": "E2E Compare"})

    r = client.post(
        "/api/bullet-bank",
        json={
            "company": "CompareCo",
            "job_title": "PM",
            "start_month": 1,
            "start_year": 2022,
            "bullet_text": "Built features.",
            "early_career": False,
        },
    )
    assert r.status_code == 200, r.text
    bullet_id = r.json()["bullet_id"]

    r = client.post(
        "/api/applications",
        json={"company_name": "E2E Compare", "role_title": "PM"},
    )
    assert r.status_code == 200
    app_id = r.json()["application_id"]

    r = client.post(
        f"/api/applications/{app_id}/versions",
        json={
            "summary_text": "Summary A",
            "selected_bullets": [
                {
                    "source_bullet_id": bullet_id,
                    "role_company": "CompareCo",
                    "role_title": "PM",
                    "date_range": "2022–Present",
                    "original_text": "Built features.",
                    "rewritten_text": "Built features.",
                    "display_mode": "expanded",
                    "sort_order": 0,
                }
            ],
            "competencies": [],
        },
    )
    assert r.status_code == 200
    v1_id = r.json()["version_id"]

    r = client.post(
        f"/api/applications/{app_id}/versions",
        json={
            "summary_text": "Summary B",
            "selected_bullets": [
                {
                    "source_bullet_id": bullet_id,
                    "role_company": "CompareCo",
                    "role_title": "PM",
                    "date_range": "2022–Present",
                    "original_text": "Built features.",
                    "rewritten_text": "Shipped key features.",
                    "display_mode": "expanded",
                    "sort_order": 0,
                }
            ],
            "competencies": [],
        },
    )
    assert r.status_code == 200
    v2_id = r.json()["version_id"]

    r = client.get(
        f"/api/applications/{app_id}/versions/compare",
        params={"version_a_id": v1_id, "version_b_id": v2_id},
    )
    assert r.status_code == 200
    data = r.json()
    assert "version_a_id" in data
    assert "version_b_id" in data
    assert "bullet_diffs" in data or "summary_differs" in data


def test_versions_revert():
    """Revert: create new version from older version."""
    r = client.get("/api/profile")
    if r.status_code != 200 or r.json() is None:
        client.post("/api/profile", json={"full_name": "E2E Revert"})

    r = client.post(
        "/api/bullet-bank",
        json={
            "company": "RevertCo",
            "job_title": "Dev",
            "start_month": 1,
            "start_year": 2021,
            "bullet_text": "Original work.",
            "early_career": False,
        },
    )
    assert r.status_code == 200, r.text
    bullet_id = r.json()["bullet_id"]

    r = client.post(
        "/api/applications",
        json={"company_name": "E2E Revert", "role_title": "Dev"},
    )
    assert r.status_code == 200
    app_id = r.json()["application_id"]

    r = client.post(
        f"/api/applications/{app_id}/versions",
        json={
            "summary_text": "V1 summary",
            "selected_bullets": [
                {
                    "source_bullet_id": bullet_id,
                    "role_company": "RevertCo",
                    "role_title": "Dev",
                    "date_range": "2021–Present",
                    "original_text": "Original work.",
                    "rewritten_text": "Original work.",
                    "display_mode": "expanded",
                    "sort_order": 0,
                }
            ],
            "competencies": [],
        },
    )
    assert r.status_code == 200
    v1_id = r.json()["version_id"]

    r = client.post(
        f"/api/applications/{app_id}/versions",
        json={
            "summary_text": "V2 summary",
            "selected_bullets": [],
            "competencies": [],
        },
    )
    assert r.status_code == 200
    v2_id = r.json()["version_id"]

    r = client.post(f"/api/applications/{app_id}/versions/from/{v1_id}/revert")
    assert r.status_code == 200
    reverted = r.json()
    assert "version_id" in reverted
    assert reverted["version_id"] != v1_id
    assert reverted["version_id"] != v2_id

    r = client.get(f"/api/applications/{app_id}/versions/{reverted['version_id']}")
    assert r.status_code == 200
    detail = r.json()
    assert detail["summary_text"] == "V1 summary"
    assert len(detail["selected_bullets"]) == 1


def test_ats_score():
    """ATS score: returns score for version with bullets (no LLM)."""
    r = client.get("/api/profile")
    if r.status_code != 200 or r.json() is None:
        client.post("/api/profile", json={"full_name": "E2E ATS"})

    r = client.post(
        "/api/bullet-bank",
        json={
            "company": "ATSCo",
            "job_title": "PM",
            "start_month": 1,
            "start_year": 2022,
            "bullet_text": "Led product strategy and stakeholder management.",
            "early_career": False,
        },
    )
    assert r.status_code == 200, r.text
    bullet_id = r.json()["bullet_id"]

    r = client.post(
        "/api/applications",
        json={"company_name": "E2E ATS", "role_title": "PM"},
    )
    assert r.status_code == 200
    app_id = r.json()["application_id"]
    r = client.put(
        f"/api/applications/{app_id}",
        json={
            "jd_text": "We need a PM with product strategy and stakeholder management skills.",
        },
    )
    assert r.status_code == 200

    r = client.post(
        f"/api/applications/{app_id}/versions",
        json={
            "summary_text": "Summary.",
            "selected_bullets": [
                {
                    "source_bullet_id": bullet_id,
                    "role_company": "ATSCo",
                    "role_title": "PM",
                    "date_range": "2022–Present",
                    "original_text": "Led product strategy.",
                    "rewritten_text": "Led product strategy and stakeholder management.",
                    "display_mode": "expanded",
                    "sort_order": 0,
                }
            ],
            "competencies": [],
        },
    )
    assert r.status_code == 200
    version_id = r.json()["version_id"]

    r = client.get(f"/api/applications/{app_id}/versions/{version_id}/ats-score")
    assert r.status_code == 200
    data = r.json()
    assert "score" in data or "ats_score" in data
    score = data.get("score", data.get("ats_score"))
    assert isinstance(score, (int, float))


def test_dismiss_checker_flag():
    """Dismiss checker flag: sets checker_status to dismissed."""
    r = client.get("/api/profile")
    if r.status_code != 200 or r.json() is None:
        client.post("/api/profile", json={"full_name": "E2E Dismiss"})

    r = client.post(
        "/api/bullet-bank",
        json={
            "company": "DismissCo",
            "job_title": "PM",
            "start_month": 1,
            "start_year": 2022,
            "bullet_text": "Shipped features.",
            "early_career": False,
        },
    )
    assert r.status_code == 200, r.text
    bullet_id = r.json()["bullet_id"]

    r = client.post(
        "/api/applications",
        json={"company_name": "E2E Dismiss", "role_title": "PM"},
    )
    assert r.status_code == 200
    app_id = r.json()["application_id"]

    r = client.post(
        f"/api/applications/{app_id}/versions",
        json={
            "summary_text": "Summary.",
            "selected_bullets": [
                {
                    "source_bullet_id": bullet_id,
                    "role_company": "DismissCo",
                    "role_title": "PM",
                    "date_range": "2022–Present",
                    "original_text": "Shipped features.",
                    "rewritten_text": "Shipped features.",
                    "display_mode": "expanded",
                    "sort_order": 0,
                }
            ],
            "competencies": [],
        },
    )
    assert r.status_code == 200
    version_id = r.json()["version_id"]

    r = client.get(f"/api/applications/{app_id}/versions/{version_id}")
    assert r.status_code == 200
    bullets = r.json().get("selected_bullets", [])
    assert len(bullets) >= 1
    sb_id = bullets[0]["selected_bullet_id"]

    r = client.post(
        f"/api/applications/{app_id}/versions/{version_id}/bullets/{sb_id}/dismiss-flag",
    )
    assert r.status_code == 200
    assert r.json().get("status") == "dismissed"

    r = client.get(f"/api/applications/{app_id}/versions/{version_id}")
    assert r.status_code == 200
    updated = next(b for b in r.json()["selected_bullets"] if b["selected_bullet_id"] == sb_id)
    assert updated.get("checker_status") == "dismissed"


def test_model_config_reset():
    """Model config: reset overrides (all or single task)."""
    r = client.get("/api/profile")
    if r.status_code != 200 or r.json() is None:
        client.post("/api/profile", json={"full_name": "E2E Config Reset"})

    r = client.put(
        "/api/model-config/generation",
        json={"temperature": 0.9},
    )
    assert r.status_code == 200
    assert r.json()["temperature"] == 0.9

    r = client.post("/api/model-config/reset")
    assert r.status_code == 200
    data = r.json()
    assert "generation" in data
    assert data["generation"]["temperature"] != 0.9

    r = client.put(
        "/api/model-config/checker",
        json={"temperature": 0.2},
    )
    assert r.status_code == 200
    r = client.post("/api/model-config/reset", params={"task": "checker"})
    assert r.status_code == 200
    assert r.json()["checker"]["temperature"] != 0.2


def test_application_reorder():
    """Application reorder: reorder within status column."""
    r = client.get("/api/profile")
    if r.status_code != 200 or r.json() is None:
        client.post("/api/profile", json={"full_name": "E2E Reorder"})

    r = client.post(
        "/api/applications",
        json={"company_name": "ReorderA", "role_title": "PM"},
    )
    assert r.status_code == 200
    app_a = r.json()["application_id"]

    r = client.post(
        "/api/applications",
        json={"company_name": "ReorderB", "role_title": "PM"},
    )
    assert r.status_code == 200
    app_b = r.json()["application_id"]

    r = client.post(
        "/api/applications/reorder",
        json={"status": "Preparing", "application_ids": [app_b, app_a]},
    )
    assert r.status_code == 204

    r = client.get("/api/applications")
    assert r.status_code == 200
    apps = [a for a in r.json() if a["application_id"] in (app_a, app_b)]
    ids = [a["application_id"] for a in apps]
    assert app_b in ids and app_a in ids


def test_bullet_bank_import_csv():
    """Bullet bank: import from CSV."""
    r = client.get("/api/profile")
    if r.status_code != 200 or r.json() is None:
        client.post("/api/profile", json={"full_name": "E2E Import"})

    csv_content = """company,job_title,date_range,bullet_text
ImportCo,PM,Jan 2022 – Present,Led product strategy and shipped features.
ImportCo,PM,Jan 2022 – Present,Built data pipeline for analytics.
"""
    r = client.post(
        "/api/bullet-bank/import",
        files={"file": ("bullets.csv", csv_content.encode("utf-8"), "text/csv")},
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert "imported_count" in data
    assert data["imported_count"] >= 2
    assert "errors" in data

    r = client.get("/api/bullet-bank")
    assert r.status_code == 200
    bullets = [b for b in r.json() if b.get("company") == "ImportCo"]
    assert len(bullets) >= 2


def test_few_shot_crud():
    """Few-shot: create, get, update, delete."""
    r = client.get("/api/profile")
    if r.status_code != 200 or r.json() is None:
        client.post("/api/profile", json={"full_name": "E2E FewShot"})

    r = client.post(
        "/api/few-shot-examples",
        json={
            "weak_bullet": "Managed projects.",
            "strong_bullet": "Led cross-functional teams to deliver 3 products on time.",
        },
    )
    assert r.status_code == 200, r.text
    ex = r.json()
    example_id = ex["example_id"]
    assert ex["weak_bullet"] == "Managed projects."

    r = client.get(f"/api/few-shot-examples/{example_id}")
    assert r.status_code == 200
    assert r.json()["strong_bullet"] == "Led cross-functional teams to deliver 3 products on time."

    r = client.put(
        f"/api/few-shot-examples/{example_id}",
        json={"strong_bullet": "Led cross-functional teams; delivered 3 products on time."},
    )
    assert r.status_code == 200
    assert "delivered 3 products" in r.json()["strong_bullet"]

    r = client.delete(f"/api/few-shot-examples/{example_id}")
    assert r.status_code == 204

    r = client.get(f"/api/few-shot-examples/{example_id}")
    assert r.status_code == 404


def test_add_bullet_from_gap():
    """Add bullet from gap: 400 when neither gap_index nor bullet_id provided."""
    r = client.get("/api/profile")
    if r.status_code != 200 or r.json() is None:
        client.post("/api/profile", json={"full_name": "E2E Add Gap"})

    r = client.post(
        "/api/applications",
        json={"company_name": "E2E Gap", "role_title": "PM"},
    )
    assert r.status_code == 200
    app_id = r.json()["application_id"]

    r = client.post(
        f"/api/applications/{app_id}/versions",
        json={
            "summary_text": "Empty",
            "selected_bullets": [],
            "competencies": [],
        },
    )
    assert r.status_code == 200
    version_id = r.json()["version_id"]

    r = client.post(
        f"/api/applications/{app_id}/versions/{version_id}/add-bullet-from-gap",
        json={},
    )
    assert r.status_code in (400, 422), f"Expected 400/422, got {r.status_code}: {r.text}"


if __name__ == "__main__":
    import pytest

    pytest.main([__file__, "-v"])
