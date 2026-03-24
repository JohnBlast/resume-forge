"""Regression tests: LLM credit-burning prevention.

These tests verify the safeguards that prevent unnecessary Anthropic API
credit consumption:
  1. SDK auto-retries are disabled (max_retries=0)
  2. Provider uses streaming to avoid idle-connection timeouts
  3. Client has an explicit timeout configured
  4. All LLM-calling routes catch APIConnectionError / APIStatusError → 502
  5. Generation route cleans up _generation_in_progress on API errors
"""

from __future__ import annotations

import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from anthropic import APIConnectionError, APIStatusError
from fastapi.testclient import TestClient

from app.main import app
from app.providers.anthropic_provider import AnthropicProvider


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def _seed_app_and_version(client: TestClient) -> tuple[str, str]:
    """Create a profile, bullet, application, and version for route tests."""
    r = client.get("/api/profile")
    if r.status_code != 200 or r.json() is None:
        client.post("/api/profile", json={"full_name": "Credit Guard Test"})
    r = client.post(
        "/api/bullet-bank",
        json={
            "company": "TestCo",
            "job_title": "Eng",
            "start_month": 1,
            "start_year": 2022,
            "bullet_text": "Built a system that processed 1M requests/day.",
            "early_career": False,
        },
    )
    assert r.status_code == 200, r.text
    bullet_id = r.json()["bullet_id"]

    r = client.post(
        "/api/applications",
        json={"company_name": "GuardCo", "role_title": "SWE"},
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
                    "role_company": "TestCo",
                    "role_title": "Eng",
                    "date_range": "2022–Present",
                    "original_text": "x",
                    "rewritten_text": "Built a system that processed 1M requests/day.",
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


# ---------------------------------------------------------------------------
# 1. AnthropicProvider configuration safeguards
# ---------------------------------------------------------------------------

class TestProviderCreditSafeguards:
    """Verify the Anthropic SDK client is configured to prevent credit waste."""

    def test_max_retries_disabled(self) -> None:
        """SDK must NOT auto-retry failed requests (each retry burns credits)."""
        with patch("app.providers.anthropic_provider.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(anthropic_api_key="test-key")
            provider = AnthropicProvider(api_key="test-key")
            assert provider._client.max_retries == 0

    def test_explicit_timeout_configured(self) -> None:
        """Client must have an explicit timeout (not rely on SDK defaults)."""
        with patch("app.providers.anthropic_provider.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(anthropic_api_key="test-key")
            provider = AnthropicProvider(api_key="test-key")
            timeout = provider._client.timeout
            assert isinstance(timeout, httpx.Timeout)
            # Connect timeout should be reasonable (not the 5-minute read timeout)
            assert timeout.connect is not None
            assert timeout.connect <= 30.0
            # Read timeout should be generous for LLM calls
            assert timeout.read is not None
            assert timeout.read >= 120.0

    def test_uses_streaming(self) -> None:
        """Provider.complete() must use messages.stream() not messages.create()
        to keep the connection alive during generation."""
        with patch("app.providers.anthropic_provider.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(anthropic_api_key="test-key")
            provider = AnthropicProvider(api_key="test-key")

            # Mock the stream context manager
            mock_message = MagicMock()
            mock_message.content = [MagicMock(type="text", text='{"key": "val"}')]
            mock_message.content[0].citations = None
            mock_message.usage = MagicMock(input_tokens=10, output_tokens=5)

            mock_stream = AsyncMock()
            mock_stream.get_final_message = AsyncMock(return_value=mock_message)
            mock_stream.__aenter__ = AsyncMock(return_value=mock_stream)
            mock_stream.__aexit__ = AsyncMock(return_value=False)

            provider._client.messages.stream = MagicMock(return_value=mock_stream)
            provider._client.messages.create = AsyncMock()

            result = asyncio.run(provider.complete(
                model="claude-sonnet-4-20250514",
                system_prompt="test",
                user_message="test",
            ))

            # stream() must be called, create() must NOT be called
            provider._client.messages.stream.assert_called_once()
            provider._client.messages.create.assert_not_called()
            assert result["content"] == '{"key": "val"}'


# ---------------------------------------------------------------------------
# 2. Route error handling — every LLM-calling route must return 502 on
#    APIConnectionError / APIStatusError instead of letting them propagate
#    as unhandled 500s.
# ---------------------------------------------------------------------------

class TestGenerationRouteErrorHandling:
    """Generation route must catch API errors and return 502."""

    @patch(
        "app.routes.generation.generate",
        new_callable=AsyncMock,
        side_effect=APIConnectionError(request=MagicMock()),
    )
    def test_connection_error_returns_502(self, _mock: AsyncMock, client: TestClient) -> None:
        r = client.get("/api/profile")
        if r.status_code != 200 or r.json() is None:
            client.post("/api/profile", json={"full_name": "Credit Guard Test"})
        r = client.post(
            "/api/applications",
            json={"company_name": "ErrCo", "role_title": "SWE"},
        )
        app_id = r.json()["application_id"]
        r = client.post(
            f"/api/applications/{app_id}/generate",
            json={"jd_text": "We need a senior software engineer with 5+ years experience " * 10},
        )
        assert r.status_code == 502
        assert "AI service" in r.json()["detail"]

    @patch(
        "app.routes.generation.generate",
        new_callable=AsyncMock,
        side_effect=APIConnectionError(request=MagicMock()),
    )
    def test_generation_in_progress_cleared_on_api_error(
        self, _mock: AsyncMock, client: TestClient
    ) -> None:
        """_generation_in_progress must be cleaned up even when API errors occur."""
        from app.routes.generation import _generation_in_progress

        r = client.post(
            "/api/applications",
            json={"company_name": "CleanupCo", "role_title": "SWE"},
        )
        app_id = r.json()["application_id"]
        jd = "We need a senior software engineer with extensive experience " * 10

        # First call fails with 502
        r = client.post(f"/api/applications/{app_id}/generate", json={"jd_text": jd})
        assert r.status_code == 502

        # The app_id must NOT be stuck in _generation_in_progress
        assert app_id not in _generation_in_progress

        # A second call should NOT get 409 (would mean cleanup failed)
        r = client.post(f"/api/applications/{app_id}/generate", json={"jd_text": jd})
        assert r.status_code != 409


class TestCheckerRouteErrorHandling:
    """Checker route must catch API errors and return 502."""

    @patch(
        "app.routes.checker.run_checker",
        new_callable=AsyncMock,
        side_effect=APIConnectionError(request=MagicMock()),
    )
    def test_connection_error_returns_502(self, _mock: AsyncMock, client: TestClient) -> None:
        app_id, version_id = _seed_app_and_version(client)
        r = client.post(f"/api/applications/{app_id}/versions/{version_id}/check")
        assert r.status_code == 502
        assert "AI service" in r.json()["detail"]

    @patch(
        "app.routes.checker.run_checker",
        new_callable=AsyncMock,
        side_effect=APIStatusError(
            "overloaded",
            response=MagicMock(status_code=529, headers={}),
            body=None,
        ),
    )
    def test_status_error_returns_502(self, _mock: AsyncMock, client: TestClient) -> None:
        app_id, version_id = _seed_app_and_version(client)
        r = client.post(f"/api/applications/{app_id}/versions/{version_id}/check")
        assert r.status_code == 502


class TestReviewRouteErrorHandling:
    """HR review route must catch API errors and return 502."""

    @patch(
        "app.routes.hr_reviewer.run_reviewer",
        new_callable=AsyncMock,
        side_effect=APIConnectionError(request=MagicMock()),
    )
    def test_connection_error_returns_502(self, _mock: AsyncMock, client: TestClient) -> None:
        app_id, version_id = _seed_app_and_version(client)
        r = client.post(f"/api/applications/{app_id}/versions/{version_id}/review")
        assert r.status_code == 502
        assert "AI service" in r.json()["detail"]


class TestBulletImprovementRouteErrorHandling:
    """Bullet improvement route must catch API errors and return 502."""

    @patch(
        "app.routes.bullet_improvement.improve_bullet",
        new_callable=AsyncMock,
        side_effect=APIConnectionError(request=MagicMock()),
    )
    def test_connection_error_returns_502(self, _mock: AsyncMock, client: TestClient) -> None:
        app_id, version_id = _seed_app_and_version(client)
        r = client.post(
            f"/api/applications/{app_id}/versions/{version_id}/improve-bullet",
            json={"selected_bullet_id": "sb_fake"},
        )
        assert r.status_code == 502
        assert "AI service" in r.json()["detail"]


class TestConsistencyCheckRouteErrorHandling:
    """Consistency check route must catch API errors and return 502."""

    @patch(
        "app.routes.consistency_check.run_consistency_check",
        new_callable=AsyncMock,
        side_effect=APIConnectionError(request=MagicMock()),
    )
    def test_connection_error_returns_502(self, _mock: AsyncMock, client: TestClient) -> None:
        app_id, version_id = _seed_app_and_version(client)
        r = client.post(
            f"/api/applications/{app_id}/versions/{version_id}/consistency-check"
        )
        assert r.status_code == 502


class TestQARouteErrorHandling:
    """QA generation route must catch API errors and return 502."""

    @patch(
        "app.services.qa_generator_service.run_qa_generate",
        new_callable=AsyncMock,
        side_effect=APIConnectionError(request=MagicMock()),
    )
    def test_connection_error_returns_502(self, _mock: AsyncMock, client: TestClient) -> None:
        app_id, version_id = _seed_app_and_version(client)
        r = client.post(
            f"/api/applications/{app_id}/versions/{version_id}/qa/generate",
            json={"questions": ["Why this role?"]},
        )
        assert r.status_code == 502
        assert "AI service" in r.json()["detail"]

    @patch(
        "app.services.qa_generator_service.run_qa_generate",
        new_callable=AsyncMock,
        side_effect=APIStatusError(
            "rate limited",
            response=MagicMock(status_code=429, headers={}),
            body=None,
        ),
    )
    def test_status_error_returns_502(self, _mock: AsyncMock, client: TestClient) -> None:
        app_id, version_id = _seed_app_and_version(client)
        r = client.post(
            f"/api/applications/{app_id}/versions/{version_id}/qa/generate",
            json={"questions": ["Why this role?"]},
        )
        assert r.status_code == 502
