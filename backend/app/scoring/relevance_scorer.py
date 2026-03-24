"""Algorithmic relevance scoring for bullet bank entries vs JD (replaces LLM scoring)."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

from app.scoring.ats_scorer import compute_keyword_match

if TYPE_CHECKING:
    from app.models.bullet_bank import BulletBankEntry


def _significant_tokens(text: str) -> list[str]:
    return [x for x in re.split(r"[^\w]+", (text or "").lower()) if len(x) >= 3]


def _requirement_hit(requirement: str, text_lower: str) -> bool:
    """Heuristic: majority of significant tokens from requirement appear in text."""
    toks = _significant_tokens(requirement)
    if not toks:
        return (requirement or "").lower().strip() in text_lower
    hits = sum(1 for t in toks if t in text_lower)
    need = max(1, (len(toks) + 1) // 2)
    return hits >= need


def _recency_score(date_range_end: str | None, end_year: int | None) -> float:
    """0–100: current role=100, 1–3y ago=75, 3–5y=50, 5+y=25, unknown=50."""
    import datetime
    now = datetime.datetime.now().year
    year: int | None = end_year
    if year is None and date_range_end:
        # Parse "2024", "Present", "2023 – Present"
        m = re.search(r"20\d{2}", date_range_end)
        if m:
            year = int(m.group(0))
        elif "present" in (date_range_end or "").lower():
            year = now
    if year is None:
        return 50.0
    if year >= now:
        return 100.0
    diff = now - year
    if diff <= 1:
        return 90.0
    if diff <= 3:
        return 75.0
    if diff <= 5:
        return 50.0
    return 25.0


def _seniority_alignment(
    bullet: "BulletBankEntry",
    seniority_signals: list[str],
) -> float:
    """0–100: overlap between bullet job_title/context and JD seniority signals."""
    if not seniority_signals:
        return 70.0  # Neutral when JD has no signals
    ctx = " ".join(
        str(x or "").lower()
        for x in [
            getattr(bullet, "job_title", ""),
            getattr(bullet, "company", ""),
            getattr(bullet, "bullet_text", "")[:200],
        ]
    )
    sig_set = {s.lower() for s in seniority_signals if s and len(str(s).strip()) >= 2}
    if not sig_set:
        return 70.0
    ctx_toks = set(_significant_tokens(ctx))
    hits = sum(1 for s in sig_set if any(t in ctx for t in s.split()))
    return min(100.0, 70.0 + (hits / max(1, len(sig_set))) * 30.0)


def compute_relevance_scores(
    jd_text: str,
    extracted_requirements: dict[str, Any],
    bullets: list["BulletBankEntry"],
    selected_bullet_ids: set[str] | None = None,
) -> list[dict[str, Any]]:
    """
    Compute relevance scores (0–100) for all bank bullets algorithmically.

    Weights: TF-IDF keyword 40%, requirement coverage 30%, seniority 20%, recency 10%.
    """
    requirements: list[str] = []
    for key in ("explicit_requirements", "implicit_requirements", "key_skills"):
        requirements.extend(extracted_requirements.get(key) or [])
    requirements = [r for r in requirements if r and str(r).strip()]

    seniority_signals = extracted_requirements.get("seniority_signals") or []
    selected_ids = selected_bullet_ids or set()

    result: list[dict[str, Any]] = []

    for b in bullets:
        bullet_text = getattr(b, "bullet_text", "") or ""
        text_lower = bullet_text.lower()

        # 40% TF-IDF/keyword overlap (keyword-only — no per-bullet embeddings)
        kw, _, _, _ = compute_keyword_match(jd_text, bullet_text)
        kw_score = float(kw)  # 0–100

        # 30% Requirement coverage
        if not requirements:
            req_score = 70.0
        else:
            hits = sum(1 for r in requirements if _requirement_hit(r, text_lower))
            req_score = min(100.0, 100.0 * hits / len(requirements))

        # 20% Seniority alignment
        sen_score = _seniority_alignment(b, seniority_signals)

        # 10% Recency
        rec_score = _recency_score(
            getattr(b, "date_range_end", None),
            getattr(b, "end_year", None),
        )

        total = (
            0.40 * kw_score
            + 0.30 * req_score
            + 0.20 * sen_score
            + 0.10 * rec_score
        )
        total = min(100, max(0, round(total, 1)))

        result.append({
            "bullet_id": b.bullet_id,
            "relevance_score": total,
            "selected": b.bullet_id in selected_ids,
        })

    return result
