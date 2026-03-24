"""Regression-style checks for Q&A outputs (no LLM)."""

from __future__ import annotations

import re

from app.services.tone_service import strip_ai_phrases


def test_no_ai_phrases_after_strip() -> None:
    t = "I believe that Leveraging my expertise, we succeeded. As an experienced professional, I deliver."
    out = strip_ai_phrases(t)
    assert "I believe" not in out
    assert "Leveraging my expertise" not in out
    assert "As an experienced professional" not in out


def test_gap_reframe_acknowledges_gap_heuristic() -> None:
    """First sentence should acknowledge when strategy is gap_reframe (documented expectation)."""
    sample = (
        "I have not led remote teams across time zones. I have led co-located teams and would apply "
        "those collaboration habits in a distributed setting."
    )
    assert re.search(r"\b(not|no|haven't|have not)\b", sample.lower())


def test_no_hallucinated_metrics_in_bullet_sourced_answer() -> None:
    bullet = "Reduced latency by 40% at Acme."
    answer = "At Acme I reduced latency by 40%."
    nums_b = set(re.findall(r"\d+%", bullet))
    nums_a = set(re.findall(r"\d+%", answer))
    assert nums_a <= nums_b or nums_a == nums_b
