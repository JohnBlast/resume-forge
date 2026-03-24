"""Tests for fallback bullet rewrite when LLM returns invalid selections."""

from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.generation_service import _rewrite_fallback_bullets_for_jd


@pytest.mark.asyncio
async def test_rewrite_fallback_bullets_updates_rewritten_text() -> None:
    """When LLM returns valid rewrites, rewritten_text is updated in place."""
    selected_data = [
        {
            "source_bullet_id": "b_abc",
            "original_text": "Led 5 engineers",
            "rewritten_text": "Led 5 engineers",
        },
    ]
    bullet_ids = {"b_abc": object()}
    jd_text = "Looking for engineering leadership experience"
    db = MagicMock(spec=AsyncSession)

    async def mock_complete(*, model, system_prompt, user_message, temperature, max_tokens):
        return {
            "content": '{"rewrites":[{"source_bullet_id":"b_abc","rewritten_text":"Led <strong>5</strong> engineers to deliver product"}]}',
            "parsed": {
                "rewrites": [
                    {
                        "source_bullet_id": "b_abc",
                        "rewritten_text": "Led <strong>5</strong> engineers to deliver product",
                    }
                ]
            },
        }

    with (
        patch("app.services.generation_service.get_provider") as mock_get_provider,
        patch("app.services.generation_service.get_effective_config", new_callable=AsyncMock) as mock_cfg,
        patch("app.services.generation_service.record_llm_call", new_callable=AsyncMock),
    ):
        mock_cfg.return_value = {"provider": "anthropic", "model": "claude-sonnet", "temperature": 0.3, "max_tokens": 2048}
        mock_provider = AsyncMock()
        mock_provider.complete = mock_complete
        mock_get_provider.return_value = mock_provider

        await _rewrite_fallback_bullets_for_jd(
            selected_data, jd_text, bullet_ids, db, "app_123"
        )

    assert selected_data[0]["rewritten_text"] == "Led <strong>5</strong> engineers to deliver product"


@pytest.mark.asyncio
async def test_rewrite_fallback_keeps_originals_on_parse_failure() -> None:
    """When LLM returns invalid or empty rewrites, original text is preserved."""
    selected_data = [
        {
            "source_bullet_id": "b_xyz",
            "original_text": "Shipped feature",
            "rewritten_text": "Shipped feature",
        },
    ]
    bullet_ids = {"b_xyz": object()}
    jd_text = "JD here"
    db = MagicMock(spec=AsyncSession)

    async def mock_complete(*, model, system_prompt, user_message, temperature, max_tokens):
        return {"content": "invalid json", "parsed": None}

    with (
        patch("app.services.generation_service.get_provider") as mock_get_provider,
        patch("app.services.generation_service.get_effective_config", new_callable=AsyncMock) as mock_cfg,
        patch("app.services.generation_service.record_llm_call", new_callable=AsyncMock),
    ):
        mock_cfg.return_value = {"provider": "anthropic", "model": "claude-sonnet", "temperature": 0.3, "max_tokens": 2048}
        mock_provider = AsyncMock()
        mock_provider.complete = mock_complete
        mock_get_provider.return_value = mock_provider

        await _rewrite_fallback_bullets_for_jd(
            selected_data, jd_text, bullet_ids, db, "app_123"
        )

    assert selected_data[0]["rewritten_text"] == "Shipped feature"
