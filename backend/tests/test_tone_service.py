"""Unit tests for tone presets and phrase stripping."""

from __future__ import annotations

from app.services.tone_service import preset_tone_profile, strip_ai_phrases


def test_preset_concise_profile() -> None:
    p = preset_tone_profile("concise")
    assert p.source == "preset"
    assert p.avg_sentence_length <= 12
    assert p.formality < 0.7


def test_preset_formal_profile() -> None:
    p = preset_tone_profile("formal")
    assert p.formality >= 0.9


def test_strip_ai_phrases() -> None:
    t = "I believe that we should proceed. In today's fast-paced environment, results matter."
    out = strip_ai_phrases(t)
    assert "I believe" not in out
    assert "today's fast-paced" not in out.lower()


def test_extract_formal_tone_placeholder() -> None:
    """Formal sample heuristic: long words → higher formality in future; preset covers constants."""
    p = preset_tone_profile("formal")
    assert p.vocabulary_level == "sophisticated"
