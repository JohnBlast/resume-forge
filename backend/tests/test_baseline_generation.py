"""Tests for baseline resume block in generation prompts."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

from app.models.profile import UserProfile
from app.services.generation_service import (
    _build_baseline_resume_block,
    _estimate_baseline_bullet_count,
)

_BACKEND_ROOT = Path(__file__).resolve().parent.parent


def test_prompt_has_baseline_placeholder():
    for name in ("generation_v1.txt", "generation_phase2_v1.txt"):
        p = _BACKEND_ROOT / "app" / "prompts" / name
        text = p.read_text(encoding="utf-8")
        assert "{baseline_resume_block}" in text
        assert "{application_instructions_tag}" in text


def test_baseline_block_contains_ba_rules():
    app = MagicMock()
    app.use_baseline_comparison = True
    prof = MagicMock(spec=UserProfile)
    prof.baseline_extracted_text = "Line one\nLine two"
    block = _build_baseline_resume_block(app, prof)
    assert "<baseline_resume>" in block
    for i in range(1, 7):
        assert f"BA-{i}:" in block


def test_baseline_block_included_when_profile_has_text():
    """Baseline block is included whenever profile has baseline text (independent of app toggle)."""
    app = MagicMock()
    app.use_baseline_comparison = False
    prof = MagicMock(spec=UserProfile)
    prof.baseline_extracted_text = "Some text"
    block = _build_baseline_resume_block(app, prof)
    assert "<baseline_resume>" in block
    assert "Some text" in block


def test_baseline_block_empty_when_no_text():
    app = MagicMock()
    prof = MagicMock(spec=UserProfile)
    prof.baseline_extracted_text = "   "
    assert _build_baseline_resume_block(app, prof) == ""


def test_estimate_baseline_bullet_count():
    assert _estimate_baseline_bullet_count("") == 0
    assert _estimate_baseline_bullet_count("  \n  ") == 0
    text = "- Bullet one\n- Bullet two\n* Bullet three"
    assert _estimate_baseline_bullet_count(text) == 3
    text_mixed = "Summary here.\n- Experience bullet 1\n- Experience bullet 2\n\nEducation: ..."
    assert _estimate_baseline_bullet_count(text_mixed) >= 2


def test_prompt_task_references_baseline():
    p = _BACKEND_ROOT / "app" / "prompts" / "generation_v1.txt"
    text = p.read_text(encoding="utf-8")
    assert "<baseline_resume>" in text
    assert "cross-reference" in text.lower() or "baseline_resume" in text
    p2 = _BACKEND_ROOT / "app" / "prompts" / "generation_phase2_v1.txt"
    assert "baseline_resume" in p2.read_text(encoding="utf-8").lower()
