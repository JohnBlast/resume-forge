"""Tests for POST .../review-baseline and POST .../baseline-comparison."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _ensure_profile(client: TestClient) -> None:
    r = client.get("/api/profile")
    if r.status_code != 200 or r.json() is None:
        client.post("/api/profile", json={"full_name": "Review Baseline Endpoint User"})


def test_returns_400_when_no_baseline(client: TestClient, test_application_id: str, test_version_id: str):
    _ensure_profile(client)
    client.delete("/api/profile/baseline")
    resp = client.post(
        f"/api/applications/{test_application_id}/versions/{test_version_id}/review-baseline"
    )
    assert resp.status_code == 400
    assert "profile" in resp.json()["detail"].lower() or "upload" in resp.json()["detail"].lower()


def test_baseline_comparison_returns_400_without_baseline_flow(
    client: TestClient, test_application_id: str, test_version_id: str
):
    """Full comparison requires baseline toggle + uploaded baseline + JD; seeded app may lack these."""
    resp = client.post(
        f"/api/applications/{test_application_id}/versions/{test_version_id}/baseline-comparison"
    )
    assert resp.status_code == 400
    detail = resp.json().get("detail", "")
    assert isinstance(detail, str) and len(detail) > 0
