"""Consistency check service — lightweight LLM audit of selected bullets (no full regeneration)."""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.extracted_requirements import ExtractedJDRequirements
from app.providers.factory import get_provider
from app.services.application_service import get_application
from app.services.llm_usage_service import record_llm_call
from app.services.model_config_service import get_effective_config
from app.services.version_service import get_version

log = logging.getLogger("resumeforge.consistency_check")

_PLAIN_TAG_RE = re.compile(r"</?[a-zA-Z][^>]*>")


def _strip_html(html: str) -> str:
    return _PLAIN_TAG_RE.sub("", html or "").strip()


def _load_prompt() -> str:
    path = Path(__file__).parent.parent / "prompts" / "consistency_check_v2.txt"
    return path.read_text(encoding="utf-8")


async def run_consistency_check(
    db: AsyncSession,
    application_id: str,
    baseline_version_id: str,
) -> dict:
    """
    Lightweight consistency check: send selected bullets + JD to LLM, get concerns.
    No full regeneration — ~2k input tokens vs ~8k+ for full generation.
    """
    app = await get_application(db, application_id)
    if not app:
        raise ValueError("Application not found")
    version = await get_version(db, application_id, baseline_version_id)
    if not version:
        raise ValueError("Version not found")
    if not app.jd_text or len(app.jd_text.strip()) < 10:
        raise ValueError("Job description required for consistency check.")

    ext_result = await db.execute(
        select(ExtractedJDRequirements).where(
            ExtractedJDRequirements.application_id == application_id
        )
    )
    extracted = ext_result.scalar_one_or_none()
    ext_dict = {}
    if extracted:
        ext_dict = {
            "explicit_requirements": extracted.explicit_requirements or [],
            "implicit_requirements": extracted.implicit_requirements or [],
            "key_skills": extracted.key_skills or extracted.extracted_keywords or [],
        }
    extracted_json = json.dumps(ext_dict, ensure_ascii=False, indent=2)

    bullets_for_prompt = []
    for sb in sorted(version.selected_bullets, key=lambda x: (x.role_company or "", x.role_title or "", x.sort_order or 0)):
        bullets_for_prompt.append({
            "selected_bullet_id": sb.selected_bullet_id,
            "source_bullet_id": sb.source_bullet_id,
            "role_company": sb.role_company,
            "role_title": sb.role_title,
            "original_text": _strip_html(sb.original_text or ""),
            "rewritten_text": _strip_html(sb.rewritten_text or ""),
        })
    selected_json = json.dumps(bullets_for_prompt, ensure_ascii=False, indent=2)

    prompt = (
        _load_prompt()
        .replace("{jd_text}", (app.jd_text or "")[:6000])
        .replace("{extracted_requirements_json}", extracted_json)
        .replace("{selected_bullets_json}", selected_json)
    )

    cfg = await get_effective_config(db, "checker")
    provider = get_provider(cfg.get("provider", "anthropic"))
    res = await provider.complete(
        model=cfg.get("model", "claude-haiku-4-5-20251001"),
        system_prompt="You output JSON only. No prose before or after.",
        user_message=prompt,
        temperature=0.0,
        max_tokens=2048,
    )
    await record_llm_call(
        db,
        application_id=application_id,
        trigger="consistency_check",
        provider=str(cfg.get("provider") or "anthropic"),
        model=str(cfg.get("model", "claude-haiku-4-5-20251001")),
        result=res,
        system_prompt="You output JSON only. No prose before or after.",
        user_message=prompt,
    )
    content = res.get("content") or ""
    parsed = res.get("parsed")
    if not parsed and content.strip():
        try:
            start = content.find("{")
            end = content.rfind("}") + 1
            if start >= 0 and end > start:
                parsed = json.loads(content[start:end])
        except json.JSONDecodeError:
            pass

    divergences = []
    bullet_by_id = {sb.selected_bullet_id: (i, sb) for i, sb in enumerate(sorted(
        version.selected_bullets,
        key=lambda x: (x.role_company or "", x.role_title or "", x.sort_order or 0),
    ))}
    if parsed and isinstance(parsed, dict):
        results = parsed.get("bullet_results") or []
        for r in results:
            if not r.get("consistent") and r.get("concern"):
                sid = r.get("selected_bullet_id")
                if sid in bullet_by_id:
                    slot_idx, sb = bullet_by_id[sid]
                    divergences.append({
                        "slot_index": slot_idx,
                        "role_company": sb.role_company or "",
                        "role_title": sb.role_title or "",
                        "divergence_type": "concern",
                        "original_source_bullet_id": sb.source_bullet_id,
                        "original_rewritten_text": sb.rewritten_text,
                        "new_source_bullet_id": None,
                        "new_rewritten_text": None,
                        "message": r.get("concern", "Flagged as potentially inconsistent."),
                    })

    return {
        "baseline_version_id": baseline_version_id,
        "new_version_id": baseline_version_id,
        "divergences": divergences,
        "divergence_count": len(divergences),
    }
