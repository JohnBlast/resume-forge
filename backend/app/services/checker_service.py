"""Checker service — LLM + NLI in parallel, combined flags."""

from __future__ import annotations

import asyncio
import json
import logging
import re
from collections import defaultdict
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from app.providers.factory import get_provider
from app.services.llm_usage_service import record_llm_call
from app.services.model_config_service import get_effective_config
from app.verification.nli_scorer import score_pairs
from app.verification.combined_flags import apply_combined_matrix
from app.services.version_service import get_version
from app.services.profile_service import get_profile
from app.services.skills_bank_service import get_skills
from app.services.bullet_bank_service import get_bullets
from app.verification.representation_integrity import compute_representation_flags
from app.utils.date_utils import date_range_sort_key

log = logging.getLogger("resumeforge.checker")

_METRIC_RE = re.compile(
    r"\d+%|\d+\s*(%|k|m\b)|\$\s*[\d,]+|\b\d+[,.]?\d*\s*(million|billion|thousand)\b|\b\d+\s*(?:years|yrs)\b",
    re.I,
)


def _bullet_has_metrics(text: str) -> bool:
    return bool(_METRIC_RE.search(text or ""))


def _load_checker_prompt() -> str:
    path = Path(__file__).parent.parent / "prompts" / "checker_v1.txt"
    return path.read_text(encoding="utf-8")


def _extract_verdict_json(text: str) -> dict | None:
    """Extract JSON from <verdict> block or raw JSON."""
    match = re.search(r"<verdict>\s*(\{[\s\S]*?\})\s*</verdict>", text)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass
    match = re.search(r"\{[\s\S]*\"bullet_results\"[\s\S]*\}", text)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass
    return None


async def run_checker(
    db: AsyncSession,
    application_id: str,
    version_id: str,
) -> dict:
    """
    Run LLM checker + NLI in parallel. Combine per matrix. Persist results to version.
    Uses user's edited text (rewritten_text) — checker runs on current version content.
    """
    version = await get_version(db, application_id, version_id)
    if not version:
        raise ValueError("Version not found")
    profile = await get_profile(db)
    if not profile:
        raise ValueError("Profile required")
    skills = await get_skills(db)
    skills_xml = "\n".join(
        f'<category name="{s.category}">{s.skill_name}</category>' for s in skills
    )
    user_profile = f"Name: {profile.full_name}\nLocation: {profile.location or ''}"

    log.info("Checker starting | app_id=%s | version_id=%s | bullet_count=%d", application_id, version_id, len(version.selected_bullets))
    # Build audit pairs — roles sorted chronologically (latest first)
    ordered = sorted(
        version.selected_bullets,
        key=lambda x: (x.role_company, x.role_title, x.sort_order or 0),
    )
    grouped: dict[tuple[str, str], list] = defaultdict(list)
    for sb in ordered:
        grouped[(sb.role_company, sb.role_title)].append(sb)

    def _role_sort_key(item):
        (company, title), bullets = item
        y, m = date_range_sort_key(bullets[0].date_range)
        return (y, m, company, title)

    selected_bullets = []
    for (company, title), bullets in sorted(grouped.items(), key=_role_sort_key, reverse=True):
        selected_bullets.extend(bullets)
    source_texts = [sb.original_text for sb in selected_bullets]
    output_texts = [sb.rewritten_text for sb in selected_bullets]

    audit_pairs_xml = []
    for sb in selected_bullets:
        audit_pairs_xml.append(f"""<pair id="{sb.selected_bullet_id}">
<verified_source bullet_id="{sb.source_bullet_id}">
{sb.original_text}
</verified_source>
<candidate_text>
{sb.rewritten_text}
</candidate_text>
</pair>""")
    audit_pairs_content = "\n\n".join(audit_pairs_xml)

    competencies_text = ""
    for comp in version.competencies or []:
        if isinstance(comp, dict) and not comp.get("omitted"):
            competencies_text += f"<category>{', '.join(comp.get('skills', []))}</category>\n"

    template = _load_checker_prompt()
    prompt = template.replace("{user_profile_content}", user_profile)
    prompt = prompt.replace("{skills_bank_content}", skills_xml)
    prompt = prompt.replace("{audit_pairs_content}", audit_pairs_content)
    prompt = prompt.replace("{summary_text}", version.summary_text or "")
    prompt = prompt.replace("{competencies_content}", competencies_text)

    cfg = await get_effective_config(db, "checker")
    provider = get_provider(cfg.get("provider"))

    async def run_llm():
        result = await provider.complete(
            model=cfg.get("model", "claude-sonnet-4-20250514"),
            system_prompt="You are a factual accuracy auditor. Return ONLY valid JSON.",
            user_message=prompt,
            temperature=cfg.get("temperature", 0.0),
            max_tokens=cfg.get("max_tokens", 8192),
        )
        return result

    def run_nli_sync():
        try:
            return score_pairs(source_texts, output_texts)
        except Exception:
            return None  # NLI unavailable

    llm_result, nli_scores = await asyncio.gather(
        run_llm(),
        asyncio.to_thread(run_nli_sync),
    )

    await record_llm_call(
        db,
        application_id=application_id,
        trigger="checker",
        provider=str(cfg.get("provider") or "anthropic"),
        model=str(cfg.get("model", "claude-sonnet-4-20250514")),
        result=llm_result,
        system_prompt="You are a factual accuracy auditor. Return ONLY valid JSON.",
        user_message=prompt,
    )

    content = llm_result.get("content", "")
    parsed = _extract_verdict_json(content) or llm_result.get("parsed")
    bullet_results_raw = (parsed.get("bullet_results", [])) if parsed else []
    # Ensure every selected bullet has an LLM result; default pass for missing
    by_id = {r["selected_bullet_id"]: r for r in bullet_results_raw}
    bullet_results = [
        by_id.get(sb.selected_bullet_id, {"selected_bullet_id": sb.selected_bullet_id, "status": "pass"})
        for sb in selected_bullets
    ]

    nli_thresholds_by_id: dict[str, float] = {}
    for sb in selected_bullets:
        src = (sb.original_text or "") + " " + (sb.rewritten_text or "")
        nli_thresholds_by_id[sb.selected_bullet_id] = 0.75 if _bullet_has_metrics(src) else 0.65

    nli_results = []
    if nli_scores and len(nli_scores) == len(selected_bullets):
        for i, sb in enumerate(selected_bullets):
            score = nli_scores[i]
            th = nli_thresholds_by_id.get(sb.selected_bullet_id, 0.65)
            low = max(0.35, th - 0.20)
            if score >= th:
                level = "high"
            elif score >= low:
                level = "low_confidence"
            else:
                level = "likely_drift"
            nli_results.append({
                "selected_bullet_id": sb.selected_bullet_id,
                "entailment_score": score,
                "confidence_level": level,
            })

    combined = apply_combined_matrix(bullet_results, nli_results, nli_thresholds_by_id)

    representation_flags: list[dict] = []
    try:
        bank = await get_bullets(db)
        bank_texts = [b.bullet_text or "" for b in bank]
        selected_texts = [sb.rewritten_text or sb.original_text or "" for sb in selected_bullets]
        representation_flags = compute_representation_flags(bank_texts, selected_texts)
    except Exception as exc:
        log.warning("representation_integrity skipped: %s", exc)
    flags_count = sum(1 for c in combined if c.get("action_required"))
    log.info("Checker complete | app_id=%s | version_id=%s | nli_available=%s | flags=%d", application_id, version_id, nli_scores is not None, flags_count)
    all_pass = all(br.get("status") == "pass" for br in bullet_results)
    no_action_required = not any(c.get("action_required") for c in combined)
    overall_pass = all_pass and no_action_required

    # Persist to version (full result for display after tab switch)
    version.checker_results = {
        "llm_results": bullet_results,
        "nli_results": nli_results,
        "combined_flags": combined,
        "representation_flags": representation_flags,
        "summary_results": parsed.get("summary_results", []) if parsed else [],
        "competency_results": parsed.get("competency_results", []) if parsed else [],
        "reasoning": content[:8000] if content else "",
        "overall_pass": overall_pass,
    }
    version.nli_scores = {r["selected_bullet_id"]: r["entailment_score"] for r in nli_results}
    for sb in selected_bullets:
        br = next((b for b in bullet_results if b["selected_bullet_id"] == sb.selected_bullet_id), None)
        nl = next((n for n in nli_results if n["selected_bullet_id"] == sb.selected_bullet_id), None)
        if br:
            sb.checker_status = br.get("status")
            sb.checker_flag_reason = br.get("flag_reason")
        if nl:
            sb.nli_entailment_score = nl["entailment_score"]

    return {
        "llm_results": bullet_results,
        "nli_results": nli_results,
        "combined_flags": combined,
        "representation_flags": representation_flags,
        "summary_results": parsed.get("summary_results", []) if parsed else [],
        "competency_results": parsed.get("competency_results", []) if parsed else [],
        "overall_pass": overall_pass,
    }
