"""Log LLM calls per application: token usage, approximate USD cost, human trigger labels."""

from __future__ import annotations

import re
import uuid
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.llm_usage_event import LlmUsageEvent
from app.services.application_service import get_application

# Human-readable labels for UI (what the user did).
TRIGGER_LABELS: dict[str, str] = {
    "extract_jd_standalone": "Extract JD requirements (JD panel)",
    "extract_jd_for_generation": "Extract JD requirements (before generate)",
    "tailoring_generate": "Generate recommendations (tailoring)",
    "checker": "Run checker",
    "hr_reviewer": "HR review (tailored resume)",
    "hr_reviewer_baseline": "HR review (baseline resume)",
    "improve_bullet": "Improve bullet",
    "fallback_rewrite": "Fallback bullet rewrite for JD",
    "consistency_check": "Consistency check",
    "gap_verify": "Verify gap addressed",
    "baseline_comparison": "Baseline vs tailored comparison",
    "qa_classify": "Q&A: classify questions",
    "qa_generate_answers": "Q&A: generate answers",
    "qa_polish": "Q&A: polish answer",
    "qa_tone_extract": "Q&A: extract tone from writing sample",
    "qa_tone_adapt": "Q&A: adapt answer tone",
}

# Approximate USD per 1M tokens (input, output). Match on lowercase substring.
# Costs are estimates from public list prices; actual billing may differ.
_MODEL_PRICE_PER_MTOK: list[tuple[re.Pattern[str], tuple[float, float]]] = [
    (re.compile(r"claude-sonnet-4|claude-3-5-sonnet|claude-3\.5-sonnet", re.I), (3.0, 15.0)),
    (re.compile(r"claude-opus|claude-3-opus", re.I), (15.0, 75.0)),
    (re.compile(r"claude-haiku|claude-3-haiku", re.I), (1.0, 5.0)),
    (re.compile(r"gpt-4o-mini", re.I), (0.15, 0.60)),
    (re.compile(r"gpt-4o", re.I), (2.5, 10.0)),
    (re.compile(r"o1-preview|o1-mini", re.I), (15.0, 60.0)),
]


def _price_per_mtok(model: str) -> tuple[float, float]:
    m = (model or "").strip()
    for pat, prices in _MODEL_PRICE_PER_MTOK:
        if pat.search(m):
            return prices
    return (3.0, 15.0)


def estimate_tokens_and_cost(
    *,
    model: str,
    result: dict[str, Any],
    system_prompt: str,
    user_message: str,
) -> tuple[int, int, float, str]:
    """
    Returns input_tokens, output_tokens, cost_usd, cost_basis.
    cost_basis: api_list_price (from API usage + table) or estimated (char heuristic).
    """
    usage = result.get("usage")
    content = result.get("content") or ""
    inp = 0
    out = 0
    if isinstance(usage, dict):
        inp = int(usage.get("input_tokens") or 0)
        out = int(usage.get("output_tokens") or 0)

    if inp > 0 or out > 0:
        pin, pout = _price_per_mtok(model)
        cost = (inp / 1_000_000.0) * pin + (out / 1_000_000.0) * pout
        return inp, out, round(cost, 6), "api_list_price"

    inp = max(1, (len(system_prompt) + len(user_message)) // 4)
    out = max(1, len(content) // 4)
    pin, pout = _price_per_mtok(model)
    cost = (inp / 1_000_000.0) * pin + (out / 1_000_000.0) * pout
    return inp, out, round(cost, 6), "estimated"


async def record_llm_call(
    db: AsyncSession,
    *,
    application_id: str,
    trigger: str,
    provider: str,
    model: str,
    result: dict[str, Any],
    system_prompt: str = "",
    user_message: str = "",
) -> None:
    """Persist one LLM completion for an application."""
    inp, out, cost, basis = estimate_tokens_and_cost(
        model=model,
        result=result,
        system_prompt=system_prompt,
        user_message=user_message,
    )
    label = TRIGGER_LABELS.get(trigger, trigger.replace("_", " ").title())
    ev = LlmUsageEvent(
        event_id=f"lue_{uuid.uuid4().hex[:12]}",
        application_id=application_id,
        trigger=trigger,
        trigger_label=label,
        provider=provider or "unknown",
        model=model or "unknown",
        input_tokens=inp,
        output_tokens=out,
        cost_usd=cost,
        cost_basis=basis,
    )
    db.add(ev)
    await db.flush()


async def list_llm_usage_for_application(
    db: AsyncSession, application_id: str
) -> dict[str, Any]:
    app = await get_application(db, application_id)
    if not app:
        return {"error": "not_found"}

    rows = (
        (
            await db.execute(
                select(LlmUsageEvent)
                .where(LlmUsageEvent.application_id == application_id)
                .order_by(desc(LlmUsageEvent.created_at))
            )
        )
        .scalars()
        .all()
    )
    total_cost = sum(r.cost_usd for r in rows)
    events = [
        {
            "event_id": r.event_id,
            "trigger": r.trigger,
            "trigger_label": r.trigger_label,
            "provider": r.provider,
            "model": r.model,
            "input_tokens": r.input_tokens,
            "output_tokens": r.output_tokens,
            "cost_usd": round(r.cost_usd, 6),
            "cost_basis": r.cost_basis,
            "created_at": r.created_at,
        }
        for r in rows
    ]
    return {
        "application_id": application_id,
        "total_calls": len(rows),
        "total_cost_usd": round(total_cost, 6),
        "events": events,
    }


