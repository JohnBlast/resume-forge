"""Integration tests for Q&A API (LLM mocked)."""

from __future__ import annotations

import asyncio
import json
import uuid
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from app.database import AsyncSessionLocal
from app.main import app
from app.models.hr_report import HRReport


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def _seed(client: TestClient) -> tuple[str, str, str]:
    r = client.get("/api/profile")
    if r.status_code != 200 or r.json() is None:
        client.post("/api/profile", json={"full_name": "QA Test User"})
    r = client.post(
        "/api/bullet-bank",
        json={
            "company": "Co",
            "job_title": "Eng",
            "start_month": 1,
            "start_year": 2020,
            "bullet_text": "Optimized API latency by 40% using Redis.",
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
            "summary_text": "Summary",
            "selected_bullets": [
                {
                    "source_bullet_id": bullet_id,
                    "role_company": "Co",
                    "role_title": "Eng",
                    "date_range": "2020–Present",
                    "original_text": "x",
                    "rewritten_text": "Optimized API latency by 40% using Redis.",
                    "display_mode": "expanded",
                    "sort_order": 0,
                }
            ],
            "competencies": [],
        },
    )
    assert r.status_code == 200, r.text
    version_id = r.json()["version_id"]
    return app_id, version_id, bullet_id


async def _insert_hr(version_id: str) -> None:
    async with AsyncSessionLocal() as db:
        hr = HRReport(
            report_id=f"hr_{uuid.uuid4().hex[:12]}",
            version_id=version_id,
            overall_score=82.0,
            category_scores={},
            gaps=[{"detail": "Remote team management", "jd_requirement": "Distributed teams"}],
            recommendations=[],
            overall_recommendation="apply_with_revisions",
        )
        db.add(hr)
        await db.commit()


def test_api_endpoint_no_hr_review(client: TestClient) -> None:
    app_id, version_id, _ = _seed(client)
    r = client.post(
        f"/api/applications/{app_id}/versions/{version_id}/qa/generate",
        json={"questions": ["Why this role?"]},
    )
    assert r.status_code == 400
    assert "HR" in r.json().get("detail", "")


@patch("app.providers.anthropic_provider.AnthropicProvider.complete", new_callable=AsyncMock)
def test_api_endpoint_success(mock_complete: AsyncMock, client: TestClient) -> None:
    app_id, version_id, _ = _seed(client)
    asyncio.run(_insert_hr(version_id))

    call_count = [0]

    async def _side_effect(**kwargs: object) -> dict:
        call_count[0] += 1
        user = str(kwargs.get("user_message") or "")
        if "<q>" in user or "<user_questions>" in user:
            body = json.dumps(
                [{"question_text": "Tell me about performance work", "question_type": "behavioral"}]
            )
            return {"content": body, "parsed": None}
        if "QA-AH-1" in user or "Expert career coach" in user:
            body = json.dumps(
                [
                    {
                        "question_text": "Tell me about performance work",
                        "answer_text": "At Co I optimized API latency by 40% using Redis.",
                        "evidence_bullet_ids": [],
                        "gap_acknowledged": False,
                    }
                ]
            )
            return {"content": body, "parsed": None}
        if "TONE_ADAPTATION_CONSTRAINTS" in user or "tone_profile_json" in user:
            return {"content": "Answer text unchanged for test.", "parsed": None}
        if "AI-sounding" in user or "Polish" in user:
            return {"content": "Polished answer without filler.", "parsed": None}
        return {"content": "[]", "parsed": None}

    mock_complete.side_effect = _side_effect

    r = client.put(
        "/api/profile",
        json={"qa_tone_source": "preset", "qa_tone_preset": "balanced"},
    )
    assert r.status_code == 200, r.text

    r = client.post(
        f"/api/applications/{app_id}/versions/{version_id}/qa/generate",
        json={"questions": ["Tell me about performance work"]},
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert "session_id" in data
    assert len(data.get("questions", [])) == 1

    r2 = client.get(f"/api/applications/{app_id}/versions/{version_id}/qa")
    assert r2.status_code == 200
    assert r2.json()["session_id"] == data["session_id"]


@patch("app.providers.anthropic_provider.AnthropicProvider.complete", new_callable=AsyncMock)
def test_persistence(mock_complete: AsyncMock, client: TestClient) -> None:
    app_id, version_id, _ = _seed(client)
    asyncio.run(_insert_hr(version_id))

    async def _side_effect(**kwargs: object) -> dict:
        user = str(kwargs.get("user_message") or "")
        if "<q>" in user:
            return {
                "content": '[{"question_text":"Q1","question_type":"behavioral"}]',
                "parsed": None,
            }
        if "QA-AH-1" in user:
            return {
                "content": '[{"question_text":"Q1","answer_text":"Answer body.","evidence_bullet_ids":[],"gap_acknowledged":false}]',
                "parsed": None,
            }
        if "tone_profile_json" in user:
            return {"content": "Answer body.", "parsed": None}
        if "AI-sounding" in user:
            return {"content": "Answer body polished.", "parsed": None}
        return {"content": "{}", "parsed": None}

    mock_complete.side_effect = _side_effect

    pr = client.put(
        "/api/profile",
        json={"qa_tone_source": "preset", "qa_tone_preset": "balanced"},
    )
    assert pr.status_code == 200, pr.text

    client.post(
        f"/api/applications/{app_id}/versions/{version_id}/qa/generate",
        json={"questions": ["Q1"]},
    )
    r = client.get(f"/api/applications/{app_id}/versions/{version_id}/qa")
    assert r.status_code == 200
    assert len(r.json()["questions"]) == 1
