"""Standalone JD extraction — single LLM call, validated structured output."""

from __future__ import annotations

import hashlib
import json
import logging
import uuid
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.application import Application
from app.models.extracted_requirements import ExtractedJDRequirements
from app.providers.factory import get_provider
from app.services.llm_usage_service import record_llm_call
from app.services.model_config_service import get_effective_config

log = logging.getLogger("resumeforge.jd_extraction")

_MAX_ITEM_LEN = 500
_MAX_LIST_ITEMS = 50


def _jd_hash(jd_text: str) -> str:
    return hashlib.sha256((jd_text or "").encode()).hexdigest()[:32]


def _dedupe_list(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for x in items or []:
        t = (x or "").strip()
        if not t:
            continue
        key = t.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(t[:_MAX_ITEM_LEN])
    return out[:_MAX_LIST_ITEMS]


def normalize_extracted_requirements(ext: dict) -> dict:
    """
    Deduplicate, cap lengths, ensure non-empty structured output.
    Raises ValueError if nothing usable remains.
    """
    out = {
        "explicit_requirements": _dedupe_list(ext.get("explicit_requirements") or []),
        "implicit_requirements": _dedupe_list(ext.get("implicit_requirements") or []),
        "key_skills": _dedupe_list(ext.get("key_skills") or []),
        "seniority_signals": _dedupe_list(ext.get("seniority_signals") or []),
        "valued_adjacent_capabilities": _dedupe_list(
            ext.get("valued_adjacent_capabilities") or []
        ),
    }
    total = sum(len(out[k]) for k in out)
    if total == 0:
        raise ValueError(
            "Extraction produced no requirements. Try a longer job description or retry."
        )
    return out


def _load_extract_prompt() -> str:
    path = Path(__file__).parent.parent / "prompts" / "generation_extract_v1.txt"
    return path.read_text(encoding="utf-8")


async def extract_and_persist_jd_requirements(
    db: AsyncSession,
    application: Application,
    jd_text: str,
    *,
    usage_trigger: str = "extract_jd_standalone",
) -> dict:
    """
    Run extraction-only LLM, validate, replace ExtractedJDRequirements for this app.
    Returns dict suitable for API (extracted_jd_requirements fields).
    """
    if not jd_text or len(jd_text.strip()) < 10:
        raise ValueError("Please paste a job description (at least 10 characters).")

    template = _load_extract_prompt()
    prompt = template.replace("{jd_text}", jd_text)

    cfg = await get_effective_config(db, "generation")
    provider = get_provider(cfg.get("provider"))
    # Low temperature for deterministic extraction
    temp = min(0.2, float(cfg.get("temperature", 0.3) or 0.3))

    result = await provider.complete(
        model=cfg.get("model", "claude-sonnet-4-20250514"),
        system_prompt="You extract structured job requirements. Return ONLY valid JSON.",
        user_message=prompt,
        temperature=temp,
        max_tokens=min(4096, int(cfg.get("max_tokens", 8192) or 8192)),
    )
    await record_llm_call(
        db,
        application_id=application.application_id,
        trigger=usage_trigger,
        provider=str(cfg.get("provider") or "anthropic"),
        model=str(cfg.get("model", "claude-sonnet-4-20250514")),
        result=result,
        system_prompt="You extract structured job requirements. Return ONLY valid JSON.",
        user_message=prompt,
    )
    parsed = result.get("parsed")
    if not parsed and result.get("content"):
        from app.utils.json_extract import parse_json_object_from_text

        parsed = parse_json_object_from_text(result.get("content") or "")
    if not isinstance(parsed, dict):
        log.error("JD extraction parse failure | app_id=%s", application.application_id)
        raise ValueError("Extraction produced an unexpected result. Please try again.")

    normalized = normalize_extracted_requirements(parsed)
    jd_hash = _jd_hash(jd_text)

    existing = await db.execute(
        select(ExtractedJDRequirements).where(
            ExtractedJDRequirements.application_id == application.application_id
        )
    )
    for row in existing.scalars().all():
        await db.delete(row)
    await db.flush()

    extraction_id = f"ext_{uuid.uuid4().hex[:8]}"
    row = ExtractedJDRequirements(
        extraction_id=extraction_id,
        application_id=application.application_id,
        explicit_requirements=normalized["explicit_requirements"],
        implicit_requirements=normalized["implicit_requirements"],
        key_skills=normalized["key_skills"],
        seniority_signals=normalized["seniority_signals"],
        valued_adjacent_capabilities=normalized["valued_adjacent_capabilities"],
        extracted_keywords=normalized["key_skills"],
        source_jd_hash=jd_hash,
    )
    db.add(row)
    await db.flush()
    await db.refresh(row)

    log.info("JD extraction persisted | app_id=%s | extraction_id=%s", application.application_id, extraction_id)
    return {
        "extraction_id": extraction_id,
        "extracted_jd_requirements": {
            "explicit_requirements": row.explicit_requirements,
            "implicit_requirements": row.implicit_requirements,
            "key_skills": row.key_skills,
            "seniority_signals": row.seniority_signals,
            "valued_adjacent_capabilities": row.valued_adjacent_capabilities or [],
            "extracted_keywords": row.extracted_keywords or [],
        },
        "source_jd_hash": jd_hash,
    }
