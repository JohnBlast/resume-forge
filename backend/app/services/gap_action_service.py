"""Add suggested bank bullets from HR gaps; optional LLM verification."""

from __future__ import annotations

import json
import logging
import re
import uuid
from pathlib import Path
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.bullet_bank import BulletBankEntry
from app.models.hr_report import HRReport
from app.models.relevance_ranking import RelevanceRanking
from app.providers.factory import get_provider
from app.schemas.application import (
    CompetencyCategorySchema,
    SelectedBulletSaveItem,
    VersionSaveRequest,
)
from app.schemas.bullet_bank import BulletBankEntryCreate
from app.config import get_settings
from app.services.llm_usage_service import record_llm_call
from app.services.model_config_service import get_effective_config
from app.services.application_service import get_application
from app.services.bullet_bank_service import create_bullet, _parse_date_range
from app.services.version_service import get_version, manual_save

log = logging.getLogger("resumeforge.gap_action")


def _format_date_range(b: BulletBankEntry) -> Optional[str]:
    s = (b.date_range_start or "").strip()
    e = (b.date_range_end or "").strip()
    if not s and not e:
        return None
    parts = [x for x in [s, e] if x]
    return " – ".join(parts) if len(parts) == 2 else (parts[0] if parts else None)


def _extract_json(text: str) -> dict | None:
    text = (text or "").strip()
    match = re.search(r"\{[\s\S]*\}", text)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass
    return None


def _bullets_to_save_items(version) -> list[SelectedBulletSaveItem]:
    """Preserve current selection order by sort_order."""
    sbs = sorted(
        list(version.selected_bullets),
        key=lambda x: (x.sort_order or 0, x.selected_bullet_id or ""),
    )
    return [
        SelectedBulletSaveItem(
            source_bullet_id=sb.source_bullet_id,
            role_company=sb.role_company,
            role_title=sb.role_title,
            date_range=sb.date_range,
            original_text=sb.original_text or "",
            rewritten_text=sb.rewritten_text or sb.original_text or "",
            display_mode=sb.display_mode or "expanded",
            relevance_score=sb.relevance_score,
            sort_order=i,
            preserved=sb.preserved,
        )
        for i, sb in enumerate(sbs)
    ]


async def _ensure_relevance_ranking(
    db: AsyncSession,
    version_id: str,
    bullet_id: str,
    relevance_score: int,
) -> None:
    res = await db.execute(
        select(RelevanceRanking).where(
            RelevanceRanking.version_id == version_id,
            RelevanceRanking.bullet_id == bullet_id,
        )
    )
    if res.scalar_one_or_none():
        return
    db.add(
        RelevanceRanking(
            ranking_id=f"rk_{uuid.uuid4().hex[:8]}",
            version_id=version_id,
            bullet_id=bullet_id,
            relevance_score=relevance_score,
            selected_by_ai=False,
        )
    )


async def _copy_hr_report_to_version(
    db: AsyncSession,
    source_version_id: str,
    target_version_id: str,
) -> None:
    res = await db.execute(
        select(HRReport).where(HRReport.version_id == source_version_id)
    )
    old = res.scalar_one_or_none()
    if not old:
        return
    new_report = HRReport(
        report_id=f"hr_{uuid.uuid4().hex[:12]}",
        version_id=target_version_id,
        overall_score=old.overall_score,
        category_scores=dict(old.category_scores or {}),
        gaps=list(old.gaps or []),
        recommendations=list(old.recommendations or []),
        overall_recommendation=old.overall_recommendation,
        recommendation_rationale=old.recommendation_rationale,
    )
    db.add(new_report)


def _start_year_from_range_start(start_s: str) -> int:
    m = re.search(r"\b(19|20)\d{2}\b", start_s)
    if not m:
        raise ValueError(
            "Include a start year in the date range (e.g. Jan 2020 – Present), or pick a role that has dates."
        )
    return int(m.group(0))


async def _create_bank_bullet_for_manual_gap(
    db: AsyncSession,
    *,
    company: str,
    job_title: str,
    bullet_text: str,
    date_range_display: Optional[str],
) -> BulletBankEntry:
    start_s, end_s = None, None
    dr = (date_range_display or "").strip()
    if dr:
        start_s, end_s = _parse_date_range(dr)
    if not start_s or not str(start_s).strip():
        raise ValueError(
            "Pick a role that includes dates, or under “Other” enter a date range with a start date "
            "(e.g. Jan 2020 – Present)."
        )
    start_s = str(start_s).strip()
    start_year = _start_year_from_range_start(start_s)
    end_norm = (end_s or "").strip()
    present = not end_norm or re.search(
        r"\b(present|current|now)\b", end_norm, re.I
    )
    return await create_bullet(
        db,
        BulletBankEntryCreate(
            company=company.strip(),
            job_title=job_title.strip(),
            bullet_text=bullet_text.strip(),
            start_year=start_year,
            date_range_start=start_s,
            date_range_end="Present" if present else (end_norm or None),
            import_source="gap_manual",
        ),
    )


async def add_bullet_from_gap(
    db: AsyncSession,
    application_id: str,
    version_id: str,
    *,
    gap_index: Optional[int] = None,
    bullet_id: Optional[str] = None,
    placement_role_company: Optional[str] = None,
    placement_role_title: Optional[str] = None,
    placement_date_range: Optional[str] = None,
    resume_bullet_text: Optional[str] = None,
):
    """
    Append a bank bullet to the version as a new selected bullet (new version via manual_save).
    Copies HR report from the source version so gap workflow can continue.
    """
    app = await get_application(db, application_id)
    if not app:
        raise ValueError("Application not found")

    version = await get_version(db, application_id, version_id)
    if not version:
        raise ValueError("Version not found")

    resolved_bullet_id: Optional[str] = (
        bullet_id.strip() if bullet_id and bullet_id.strip() else None
    )
    relevance_from_gap: int = 50
    resume_override = (resume_bullet_text or "").strip() or None
    bank_bullet: Optional[BulletBankEntry] = None

    if resolved_bullet_id:
        pass  # explicit bullet_id wins
    elif gap_index is not None:
        if not version.hr_report or not version.hr_report.gaps:
            raise ValueError("No HR report or gaps for this version")
        gaps = version.hr_report.gaps
        if gap_index < 0 or gap_index >= len(gaps):
            raise ValueError("Invalid gap index")
        gap = gaps[gap_index]
        if not isinstance(gap, dict):
            raise ValueError("Invalid gap data")
        mb = gap.get("matching_bank_bullet")
        if isinstance(mb, dict) and mb.get("bullet_id"):
            resolved_bullet_id = str(mb["bullet_id"])
            rs = mb.get("relevance_score")
            if isinstance(rs, (int, float)):
                relevance_from_gap = int(rs)
        else:
            if not resume_override:
                raise ValueError(
                    "This gap has no suggested bullet. Enter your bullet text, choose company/job title "
                    "(and dates if needed), then click Add to resume."
                )
            co = (placement_role_company or "").strip()
            ji = (placement_role_title or "").strip()
            if not co or not ji:
                raise ValueError("Choose where this bullet belongs (company and job title), or use Other to enter them.")
            bank_bullet = await _create_bank_bullet_for_manual_gap(
                db,
                company=co,
                job_title=ji,
                bullet_text=resume_override,
                date_range_display=placement_date_range,
            )
            resolved_bullet_id = bank_bullet.bullet_id
            relevance_from_gap = 55
    else:
        raise ValueError("Provide gap_index or bullet_id")

    selected_ids = {b.source_bullet_id for b in version.selected_bullets}
    if resolved_bullet_id in selected_ids:
        raise ValueError("This bullet is already in your recommendations")

    if bank_bullet is None:
        b_result = await db.execute(
            select(BulletBankEntry).where(
                BulletBankEntry.bullet_id == resolved_bullet_id,
                BulletBankEntry.profile_id == app.profile_id,
            )
        )
        bank_bullet = b_result.scalar_one_or_none()
        if not bank_bullet:
            raise ValueError("Bank bullet not found")

    items = _bullets_to_save_items(version)
    dr = _format_date_range(bank_bullet)
    role_co = (placement_role_company or "").strip() or bank_bullet.company
    role_ti = (placement_role_title or "").strip() or bank_bullet.job_title
    dr_use = dr
    if placement_date_range is not None:
        dr_trim = (placement_date_range or "").strip()
        dr_use = dr_trim if dr_trim else dr
    orig_text = bank_bullet.bullet_text
    rew_text = resume_override if resume_override else orig_text
    new_item = SelectedBulletSaveItem(
        source_bullet_id=bank_bullet.bullet_id,
        role_company=role_co,
        role_title=role_ti,
        date_range=dr_use,
        original_text=orig_text,
        rewritten_text=rew_text,
        display_mode="expanded",
        relevance_score=relevance_from_gap,
        sort_order=len(items),
        preserved=None,
    )
    items.append(new_item)

    competencies = [
        CompetencyCategorySchema(
            category=c.get("category", "Other"),
            skills=list(c.get("skills", [])),
            omitted=bool(c.get("omitted", False)),
        )
        if isinstance(c, dict)
        else CompetencyCategorySchema(
            category=getattr(c, "category", "Other"),
            skills=list(getattr(c, "skills", []) or []),
            omitted=bool(getattr(c, "omitted", False)),
        )
        for c in (version.competencies or [])
    ]

    save_req = VersionSaveRequest(
        summary_text=version.summary_text or "",
        selected_bullets=items,
        competencies=competencies,
        role_display_modes=dict(version.role_display_modes or {}),
        condensed_lines=dict(version.condensed_lines or {}),
    )

    source_vid = version.version_id
    new_version = await manual_save(db, application_id, save_req)
    await _ensure_relevance_ranking(
        db, new_version.version_id, resolved_bullet_id, relevance_from_gap
    )
    await _copy_hr_report_to_version(db, source_vid, new_version.version_id)
    await db.flush()
    await db.refresh(new_version)
    log.info(
        "add_bullet_from_gap | app=%s | from_ver=%s | to_ver=%s | bullet=%s",
        application_id,
        source_vid,
        new_version.version_id,
        resolved_bullet_id,
    )
    return new_version


async def verify_gap_addressed(
    db: AsyncSession,
    application_id: str,
    version_id: str,
    gap_index: int,
    bullet_text: Optional[str] = None,
) -> dict[str, Any]:
    """LLM check: does bullet text address the gap's JD requirement?"""
    version = await get_version(db, application_id, version_id)
    if not version:
        raise ValueError("Version not found")
    if not version.hr_report or not version.hr_report.gaps:
        raise ValueError("No HR report or gaps for this version")
    gaps = version.hr_report.gaps
    if gap_index < 0 or gap_index >= len(gaps):
        raise ValueError("Invalid gap index")
    gap = gaps[gap_index]
    if not isinstance(gap, dict):
        raise ValueError("Invalid gap data")

    jd_requirement = (gap.get("jd_requirement") or "").strip()
    if not jd_requirement:
        raise ValueError("Gap has no jd_requirement text")

    text = (bullet_text or "").strip()
    if not text:
        mb = gap.get("matching_bank_bullet")
        if isinstance(mb, dict) and mb.get("bullet_text"):
            text = str(mb["bullet_text"]).strip()
        if not text:
            raise ValueError("Provide bullet_text or ensure gap has matching_bank_bullet text")

    prompt_path = Path(__file__).resolve().parent.parent / "prompts" / "gap_verification_v1.txt"
    template = prompt_path.read_text(encoding="utf-8")
    prompt = template.replace("{jd_requirement}", jd_requirement)
    prompt = prompt.replace("{bullet_text}", text)

    cfg = await get_effective_config(db, "reviewer")
    provider = get_provider(cfg.get("provider"))
    gap_model = get_settings().gap_verification_model
    result = await provider.complete(
        model=gap_model,
        system_prompt="You evaluate resume bullets against job requirements. Return ONLY valid JSON.",
        user_message=prompt,
        temperature=min(float(cfg.get("temperature", 0.2)), 0.3),
        max_tokens=512,
    )
    await record_llm_call(
        db,
        application_id=application_id,
        trigger="gap_verify",
        provider=str(cfg.get("provider") or "anthropic"),
        model=str(gap_model),
        result=result,
        system_prompt="You evaluate resume bullets against job requirements. Return ONLY valid JSON.",
        user_message=prompt,
    )
    content = result.get("content", "")
    parsed = _extract_json(content) or result.get("parsed")
    if not parsed or not isinstance(parsed, dict):
        raise ValueError("Verification produced invalid response. Try again.")

    addressed = bool(parsed.get("addressed"))
    reason = str(parsed.get("reason") or "").strip() or "No reason provided."
    return {"addressed": addressed, "reason": reason}
