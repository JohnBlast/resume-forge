"""HR reviewer service — evaluate resume against JD, persist HRReport."""

from __future__ import annotations

import json
import logging
import re
import uuid
from collections import defaultdict
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.application import Application
from app.models.application_version import ApplicationVersion
from app.models.bullet_bank import BulletBankEntry
from app.models.extracted_requirements import ExtractedJDRequirements
from app.models.relevance_ranking import RelevanceRanking
from app.models.hr_report import HRReport
from app.providers.factory import get_provider
from app.services.version_service import get_version
from app.services.application_service import get_application
from app.config import get_settings
from app.services.llm_usage_service import record_llm_call
from app.services.model_config_service import get_effective_config
from app.utils.date_utils import date_range_sort_key
from app.utils.json_extract import parse_json_object_from_text

log = logging.getLogger("resumeforge.reviewer")


def _load_reviewer_prompt() -> str:
    path = Path(__file__).parent.parent / "prompts" / "hr_reviewer_v1.txt"
    return path.read_text(encoding="utf-8")


def _load_baseline_reviewer_prompt() -> str:
    path = Path(__file__).parent.parent / "prompts" / "hr_reviewer_baseline_v1.txt"
    return path.read_text(encoding="utf-8")


def _extract_json_greedy_fallback(text: str) -> dict | None:
    """Last resort only: greedy regex often breaks on nested JSON in HR reports."""
    text = text.strip()
    match = re.search(r"\{[\s\S]*\}", text)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass
    return None


def _parse_hr_report_json(content: str, llm_result: dict) -> dict | None:
    """
    Parse HR reviewer JSON. Prefer provider `parsed`, then bracket-balanced extraction
    (fixes malformed JSON errors when the model nests objects or adds preamble text).
    """
    p = llm_result.get("parsed")
    if isinstance(p, dict) and p:
        return p
    out = parse_json_object_from_text(content or "")
    if out:
        return out
    return _extract_json_greedy_fallback(content or "")


def _escape_xml(s: str) -> str:
    return (s or "").replace("<", "&lt;").replace(">", "&gt;")


def _cite_bullets_in_text(text: str, bullet_map: dict[str, str]) -> str:
    """Replace bullet IDs (e.g. b_41e23f5e) with human-readable citations."""
    if not text or not isinstance(text, str):
        return text
    for bid, btext in bullet_map.items():
        if not btext:
            continue
        # Truncate long bullets for readability
        cite = btext.strip()
        if len(cite) > 120:
            cite = cite[:117] + "..."
        replacement = f'"{cite}"'
        text = text.replace(bid, replacement)
    return text


def _cite_bullets_in_report(parsed: dict, bullet_map: dict[str, str]) -> None:
    """Mutate parsed HR report: replace bullet IDs with citations in all text fields."""
    for gap in parsed.get("gaps", []):
        if isinstance(gap, dict):
            for key in ("detail", "jd_requirement"):
                if gap.get(key) and isinstance(gap[key], str):
                    gap[key] = _cite_bullets_in_text(gap[key], bullet_map)
            mb = gap.get("matching_bank_bullet")
            if isinstance(mb, dict) and mb.get("bullet_id"):
                # Ensure bullet_text is present for display; ID is already in map
                pass
    for rec in parsed.get("recommendations", []):
        if isinstance(rec, dict):
            for key in ("action", "reason"):
                if rec.get(key) and isinstance(rec[key], str):
                    rec[key] = _cite_bullets_in_text(rec[key], bullet_map)
    if parsed.get("recommendation_rationale") and isinstance(
        parsed["recommendation_rationale"], str
    ):
        parsed["recommendation_rationale"] = _cite_bullets_in_text(
            parsed["recommendation_rationale"], bullet_map
        )


async def run_reviewer(
    db: AsyncSession,
    application_id: str,
    version_id: str,
) -> dict:
    """
    Run HR reviewer. Uses extracted JD requirements if available.
    Persists HRReport, updates application.latest_hr_score.
    """
    app = await get_application(db, application_id)
    if not app:
        raise ValueError("Application not found")
    version = await get_version(db, application_id, version_id)
    if not version:
        raise ValueError("Version not found")

    # Load extracted requirements
    result = await db.execute(
        select(ExtractedJDRequirements).where(
            ExtractedJDRequirements.application_id == application_id
        )
    )
    extracted = result.scalar_one_or_none()

    jd_text = app.jd_text or ""
    log.info("HR review starting | app_id=%s | version_id=%s | has_extracted=%s", application_id, version_id, extracted is not None)
    # Build JD requirements section
    if extracted:
        explicit = "\n".join(f"- {r}" for r in (extracted.explicit_requirements or []))
        implicit = "\n".join(f"- {r}" for r in (extracted.implicit_requirements or []))
        key_skills = "\n".join(f"- {s}" for s in (extracted.key_skills or []))
        seniority = "\n".join(f"- {s}" for s in (extracted.seniority_signals or []))
        adjacent = "\n".join(
            f"- {c}" for c in (getattr(extracted, "valued_adjacent_capabilities", None) or [])
        )
    else:
        explicit = implicit = key_skills = seniority = adjacent = "(Structured requirements not available — review based on direct JD interpretation.)"

    # Load unused bullets: relevance_rankings where selected_by_ai=false, score >= 10
    # (was 20 — include near-match/transferable bullets for gap suggestions)
    rr_result = await db.execute(
        select(RelevanceRanking)
        .options(selectinload(RelevanceRanking.bullet))
        .where(
            RelevanceRanking.version_id == version_id,
            RelevanceRanking.selected_by_ai == False,  # noqa: E712
            RelevanceRanking.relevance_score >= 10,
        )
        .order_by(RelevanceRanking.relevance_score.desc())
        .limit(50)
    )
    rankings = list(rr_result.scalars().all())

    unused_bullets_xml = []
    for r in rankings:
        if r.bullet:
            unused_bullets_xml.append(
                f'<bullet id="{r.bullet_id}" company="{_escape_xml(r.bullet.company)}" score="{r.relevance_score}">\n'
                f"{_escape_xml(r.bullet.bullet_text)}\n</bullet>"
            )
    if not unused_bullets_xml:
        unused_bullets_xml = ["<note>All bank content is already included in the resume.</note>"]

    # Build resume XML — roles sorted chronologically (latest first)
    selected = sorted(
        version.selected_bullets,
        key=lambda x: (x.role_company, x.role_title, x.sort_order or 0),
    )
    grouped: dict[tuple[str, str], list] = defaultdict(list)
    for sb in selected:
        key = (sb.role_company, sb.role_title)
        grouped[key].append(sb)

    def _role_sort_key(item):
        (company, title), bullets = item
        y, m = date_range_sort_key(bullets[0].date_range)
        return (y, m, company, title)

    role_parts = []
    for (company, title), bullets in sorted(grouped.items(), key=_role_sort_key, reverse=True):
        first = bullets[0]
        display = first.display_mode
        dates = first.date_range or ""
        condensed = version.condensed_lines.get(company, "")
        if display == "expanded":
            bullet_lines = "\n".join(
                f"<bullet>{_escape_xml(sb.rewritten_text)}</bullet>" for sb in bullets
            )
            role_parts.append(
                f'<role company="{_escape_xml(company)}" title="{_escape_xml(title)}" dates="{dates}" display="{display}">\n{bullet_lines}\n</role>'
            )
        else:
            role_parts.append(
                f'<role company="{_escape_xml(company)}" title="{_escape_xml(title)}" dates="{dates}" display="{display}">\n'
                f"<condensed>{_escape_xml(condensed)}</condensed>\n</role>"
            )

    experience_xml = "\n".join(role_parts) if role_parts else "<note>No experience listed.</note>"

    comp_parts = []
    for comp in version.competencies or []:
        if isinstance(comp, dict) and not comp.get("omitted"):
            skills = comp.get("skills", [])
            cat = comp.get("category", "Other")
            comp_parts.append(f'<category name="{_escape_xml(cat)}">\n{", ".join(skills)}\n</category>')

    omitted_parts = []
    for comp in version.competencies or []:
        if isinstance(comp, dict) and comp.get("omitted"):
            cat = comp.get("category", "Other")
            reason = comp.get("omission_reason", "")
            omitted_parts.append(f'<category name="{_escape_xml(cat)}" reason="{_escape_xml(reason)}" />')

    omitted_xml = ""
    if omitted_parts:
        omitted_xml = "\n<omitted_categories>\n" + "\n".join(omitted_parts) + "\n</omitted_categories>"

    resume_xml = f"""<summary>
{_escape_xml(version.summary_text or "")}
</summary>

<experience>
{experience_xml}
</experience>

<competencies>
{"".join(comp_parts) if comp_parts else "<note>No competencies.</note>"}
</competencies>
{omitted_xml}"""

    template = _load_reviewer_prompt()
    prompt = (
        template.replace("{explicit_requirements}", explicit)
        .replace("{implicit_requirements}", implicit)
        .replace("{key_skills}", key_skills)
        .replace("{seniority_signals}", seniority)
        .replace("{valued_adjacent_capabilities}", adjacent)
        .replace("{job_description}", _escape_xml(jd_text))
        .replace("{resume_xml}", resume_xml)
        .replace("{unused_bullets_xml}", "\n\n".join(unused_bullets_xml))
    )

    cfg = await get_effective_config(db, "reviewer")
    provider = get_provider(cfg.get("provider"))
    result = await provider.complete(
        model=cfg.get("model", "claude-sonnet-4-20250514"),
        system_prompt="You are a skeptical HR reviewer. Return ONLY valid JSON.",
        user_message=prompt,
        temperature=cfg.get("temperature", 0.2),
        max_tokens=cfg.get("max_tokens", 8192),
    )
    await record_llm_call(
        db,
        application_id=application_id,
        trigger="hr_reviewer",
        provider=str(cfg.get("provider") or "anthropic"),
        model=str(cfg.get("model", "claude-sonnet-4-20250514")),
        result=result,
        system_prompt="You are a skeptical HR reviewer. Return ONLY valid JSON.",
        user_message=prompt,
    )
    content = result.get("content", "")
    parsed = _parse_hr_report_json(content, result)
    if not parsed:
        raise ValueError("HR review produced malformed JSON. Please try again.")

    # Replace bullet IDs (e.g. b_41e23f5e) with human-readable citations
    bank_result = await db.execute(
        select(BulletBankEntry).where(BulletBankEntry.profile_id == app.profile_id)
    )
    bullet_map = {b.bullet_id: (b.bullet_text or "") for b in bank_result.scalars().all()}
    _cite_bullets_in_report(parsed, bullet_map)

    # Replace old report so we always show the latest
    if version.hr_report:
        await db.delete(version.hr_report)
        await db.flush()

    # Persist HRReport
    report_id = f"hr_{uuid.uuid4().hex[:12]}"
    report = HRReport(
        report_id=report_id,
        version_id=version_id,
        overall_score=float(parsed.get("overall_score", 0)),
        category_scores=parsed.get("category_scores", {}),
        gaps=parsed.get("gaps", []),
        recommendations=parsed.get("recommendations", []),
        overall_recommendation=parsed.get("overall_recommendation", "significant_gaps"),
        recommendation_rationale=parsed.get("recommendation_rationale"),
    )
    db.add(report)

    # Update application latest_hr_score
    app.latest_hr_score = report.overall_score
    log.info("HR review complete | app_id=%s | version_id=%s | score=%.1f | gap_count=%d", application_id, version_id, report.overall_score, len(report.gaps))
    return {
        "overall_score": report.overall_score,
        "category_scores": report.category_scores,
        "gaps": report.gaps,
        "recommendations": report.recommendations,
        "overall_recommendation": report.overall_recommendation,
        "recommendation_rationale": report.recommendation_rationale,
        "regeneration_candidates": parsed.get("regeneration_candidates") or [],
    }


async def run_reviewer_on_text(
    db: AsyncSession,
    application_id: str,
    resume_text: str,
) -> dict:
    """
    Run HR reviewer on raw resume text (e.g. a baseline resume).
    Uses the baseline-specific prompt (no bank bullets, no structured XML).
    Returns the same core dict shape as run_reviewer but does NOT persist an HRReport row.
    """
    app = await get_application(db, application_id)
    if not app:
        raise ValueError("Application not found")

    extracted_row = await db.execute(
        select(ExtractedJDRequirements).where(
            ExtractedJDRequirements.application_id == application_id
        )
    )
    extracted = extracted_row.scalar_one_or_none()

    jd_text = app.jd_text or ""
    log.info(
        "HR review on baseline text starting | app_id=%s | text_len=%d",
        application_id,
        len(resume_text),
    )

    if extracted:
        explicit = "\n".join(f"- {r}" for r in (extracted.explicit_requirements or []))
        implicit = "\n".join(f"- {r}" for r in (extracted.implicit_requirements or []))
        key_skills = "\n".join(f"- {s}" for s in (extracted.key_skills or []))
        seniority = "\n".join(f"- {s}" for s in (extracted.seniority_signals or []))
        adjacent = "\n".join(
            f"- {c}"
            for c in (getattr(extracted, "valued_adjacent_capabilities", None) or [])
        )
    else:
        explicit = implicit = key_skills = seniority = adjacent = (
            "(Structured requirements not available — review based on direct JD interpretation.)"
        )

    template = _load_baseline_reviewer_prompt()
    prompt = (
        template.replace("{explicit_requirements}", explicit)
        .replace("{implicit_requirements}", implicit)
        .replace("{key_skills}", key_skills)
        .replace("{seniority_signals}", seniority)
        .replace("{valued_adjacent_capabilities}", adjacent)
        .replace("{job_description}", _escape_xml(jd_text))
        .replace("{resume_text}", _escape_xml(resume_text))
    )

    cfg = await get_effective_config(db, "reviewer")
    provider = get_provider(cfg.get("provider"))
    baseline_model = get_settings().reviewer_baseline_model
    llm_result = await provider.complete(
        model=baseline_model,
        system_prompt="You are a skeptical HR reviewer. Return ONLY valid JSON.",
        user_message=prompt,
        temperature=cfg.get("temperature", 0.2),
        max_tokens=cfg.get("max_tokens", 8192),
    )
    await record_llm_call(
        db,
        application_id=application_id,
        trigger="hr_reviewer_baseline",
        provider=str(cfg.get("provider") or "anthropic"),
        model=str(baseline_model),
        result=llm_result,
        system_prompt="You are a skeptical HR reviewer. Return ONLY valid JSON.",
        user_message=prompt,
    )
    content = llm_result.get("content", "")
    parsed = _parse_hr_report_json(content, llm_result)
    if not parsed:
        raise ValueError("HR review produced malformed JSON. Please try again.")

    log.info(
        "HR review on baseline complete | app_id=%s | score=%.1f",
        application_id,
        float(parsed.get("overall_score", 0)),
    )
    return {
        "overall_score": float(parsed.get("overall_score", 0)),
        "category_scores": parsed.get("category_scores", {}),
        "gaps": parsed.get("gaps", []),
        "recommendations": parsed.get("recommendations", []),
        "overall_recommendation": parsed.get("overall_recommendation", "significant_gaps"),
        "recommendation_rationale": parsed.get("recommendation_rationale"),
    }
