"""Heuristic representation integrity checks — no LLM."""

from __future__ import annotations

import re
from typing import Any

_LEADERSHIP_RE = re.compile(
    r"\b(lead|led|leading|managed|director|vp|head of|mentor|stakeholder|"
    r"executive|team of|people manager|oversaw|championed)\b",
    re.I,
)


def _leadership_ratio(texts: list[str]) -> float:
    if not texts:
        return 0.0
    hits = sum(1 for t in texts if _LEADERSHIP_RE.search(t or ""))
    return hits / len(texts)


def compute_representation_flags(
    bank_bullet_texts: list[str],
    selected_bullet_texts: list[str],
) -> list[dict[str, Any]]:
    """
    Compare selected bullets vs full bank baseline.

    Returns representation_flags: [{type, severity, description}, ...]
    """
    flags: list[dict[str, Any]] = []
    if not bank_bullet_texts or not selected_bullet_texts:
        return flags

    bank_lr = _leadership_ratio(bank_bullet_texts)
    sel_lr = _leadership_ratio(selected_bullet_texts)
    if bank_lr > 0.05 and sel_lr > bank_lr * 1.35 and sel_lr > 0.35:
        flags.append({
            "type": "seniority_inflation",
            "severity": "medium",
            "description": (
                "Selected bullets use more leadership/scope language than your bank baseline "
                "for this role mix. Verify titles and scope match verified experience."
            ),
        })

    # Scope distortion: few execution/detail bullets vs bank average length / diversity
    avg_bank = sum(len((t or "").split()) for t in bank_bullet_texts) / max(
        1, len(bank_bullet_texts)
    )
    avg_sel = sum(len((t or "").split()) for t in selected_bullet_texts) / max(
        1, len(selected_bullet_texts)
    )
    if avg_bank > 25 and avg_sel < avg_bank * 0.65:
        flags.append({
            "type": "scope_distortion",
            "severity": "low",
            "description": (
                "Tailored bullets are much shorter on average than your bank entries — "
                "ensure material scope and outcomes were not dropped."
            ),
        })

    # Over-optimization: concentration in top-weighted bullets (proxy: very high overlap words)
    if len(selected_bullet_texts) >= 5:
        from collections import Counter

        words: Counter[str] = Counter()
        for t in selected_bullet_texts:
            for w in re.findall(r"[a-zA-Z]{4,}", (t or "").lower()):
                words[w] += 1
        top_words = {w for w, _ in words.most_common(8)}
        overlap_hits = sum(
            1
            for t in selected_bullet_texts
            if sum(1 for w in top_words if w in (t or "").lower()) >= 4
        )
        if overlap_hits >= max(3, len(selected_bullet_texts) // 2):
            flags.append({
                "type": "over_optimization",
                "severity": "low",
                "description": (
                    "Several bullets share the same standout phrases — check for "
                    "keyword repetition without distinct evidence per bullet."
                ),
            })

    return flags
