"""Version service — get version, list versions, manual save, revert, build resume content."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.application_version import ApplicationVersion
from app.models.bullet_bank import BulletBankEntry
from app.models.selected_bullet import SelectedBullet
from app.models.relevance_ranking import RelevanceRanking
from app.services.application_service import get_application
from app.services.profile_service import PROFILE_ID


async def get_role_metadata_from_bank(
    db: AsyncSession, source_bullet_ids: list[str]
) -> dict[str, dict]:
    """Load bullet bank entries. Returns {bullet_id: {company, job_title, city, country, product, early_career}}."""
    if not source_bullet_ids:
        return {}
    result = await db.execute(
        select(BulletBankEntry).where(
            BulletBankEntry.bullet_id.in_(source_bullet_ids),
            BulletBankEntry.profile_id == PROFILE_ID,
        )
    )
    entries = list(result.scalars().all())
    return {
        e.bullet_id: {
            "company": e.company,
            "job_title": e.job_title,
            "city": e.city,
            "country": e.country,
            "product": e.product,
            "early_career": bool(e.early_career),
        }
        for e in entries
    }


def resolve_role_metadata(sb: SelectedBullet, bank_map: dict[str, dict]) -> tuple[str, str, str | None, str | None, str | None]:
    """Return (role_company, role_title, role_city, role_country, role_product) resolved from bank or sb."""
    bank = bank_map.get(sb.source_bullet_id) if bank_map else None
    if bank:
        return (
            bank.get("company") or sb.role_company,
            bank.get("job_title") or sb.role_title,
            bank.get("city"),
            bank.get("country"),
            bank.get("product"),
        )
    return (sb.role_company, sb.role_title, sb.role_city, sb.role_country, sb.role_product)


async def list_versions(
    db: AsyncSession, application_id: str
) -> list[ApplicationVersion]:
    """List all versions for an application, newest first."""
    app = await get_application(db, application_id)
    if not app:
        return []
    result = await db.execute(
        select(ApplicationVersion)
        .where(ApplicationVersion.application_id == application_id)
        .order_by(ApplicationVersion.version_number.desc())
    )
    return list(result.scalars().all())


async def get_version(
    db: AsyncSession, application_id: str, version_id: str
) -> ApplicationVersion | None:
    """Get a version by ID, ensuring it belongs to the application."""
    result = await db.execute(
        select(ApplicationVersion)
        .options(
            selectinload(ApplicationVersion.selected_bullets).selectinload(
                SelectedBullet.source_bullet
            ),
            selectinload(ApplicationVersion.relevance_rankings),
            selectinload(ApplicationVersion.hr_report),
        )
        .where(
            ApplicationVersion.version_id == version_id,
            ApplicationVersion.application_id == application_id,
        )
    )
    return result.scalar_one_or_none()


async def manual_save(
    db: AsyncSession,
    application_id: str,
    data: "VersionSaveRequest",
) -> ApplicationVersion:
    """Create new version from user edits (manual save). Trigger=manual_save."""
    app = await get_application(db, application_id)
    if not app:
        raise ValueError("Application not found")

    # Get next version number
    versions = await list_versions(db, application_id)
    version_number = (versions[0].version_number + 1) if versions else 1

    version_id = f"ver_{uuid.uuid4().hex[:12]}"
    version = ApplicationVersion(
        version_id=version_id,
        application_id=application_id,
        version_number=version_number,
        trigger="manual_save",
        summary_text=data.summary_text or None,
        competencies=[c.model_dump() if not isinstance(c, dict) else c for c in data.competencies],
        role_display_modes=data.role_display_modes,
        condensed_lines=data.condensed_lines,
    )
    db.add(version)
    await db.flush()

    # Create selected bullets
    for i, sb in enumerate(data.selected_bullets):
        sel = SelectedBullet(
            selected_bullet_id=f"sb_{uuid.uuid4().hex[:8]}",
            version_id=version_id,
            source_bullet_id=sb.source_bullet_id,
            role_company=sb.role_company,
            role_title=sb.role_title,
            role_city=getattr(sb, "role_city", None),
            role_country=getattr(sb, "role_country", None),
            role_product=getattr(sb, "role_product", None),
            date_range=sb.date_range,
            original_text=sb.original_text,
            rewritten_text=sb.rewritten_text,
            display_mode=sb.display_mode or "expanded",
            relevance_score=sb.relevance_score,
            sort_order=sb.sort_order if sb.sort_order is not None else i,
            preserved=sb.preserved,
        )
        db.add(sel)

    # Copy relevance_rankings from latest version if available
    if versions:
        latest = await get_version(db, application_id, versions[0].version_id)
        if latest and latest.relevance_rankings:
            for rr in latest.relevance_rankings:
                new_rr = RelevanceRanking(
                    ranking_id=f"rk_{uuid.uuid4().hex[:8]}",
                    version_id=version_id,
                    bullet_id=rr.bullet_id,
                    relevance_score=rr.relevance_score,
                    selected_by_ai=rr.selected_by_ai,
                )
                db.add(new_rr)

    await db.flush()
    await db.refresh(version)
    return version


async def revert_to_version(
    db: AsyncSession,
    application_id: str,
    source_version_id: str,
) -> ApplicationVersion:
    """Create new version by copying content from an older version."""
    source = await get_version(db, application_id, source_version_id)
    if not source:
        raise ValueError("Source version not found")

    versions = await list_versions(db, application_id)
    version_number = (versions[0].version_number + 1) if versions else 1

    version_id = f"ver_{uuid.uuid4().hex[:12]}"
    version = ApplicationVersion(
        version_id=version_id,
        application_id=application_id,
        version_number=version_number,
        trigger="manual_save",
        summary_text=source.summary_text,
        competencies=source.competencies or [],
        role_display_modes=source.role_display_modes or {},
        condensed_lines=source.condensed_lines or {},
    )
    db.add(version)
    await db.flush()

    for sb in source.selected_bullets:
        sel = SelectedBullet(
            selected_bullet_id=f"sb_{uuid.uuid4().hex[:8]}",
            version_id=version_id,
            source_bullet_id=sb.source_bullet_id,
            role_company=sb.role_company,
            role_title=sb.role_title,
            role_city=sb.role_city,
            role_country=sb.role_country,
            role_product=sb.role_product,
            date_range=sb.date_range,
            original_text=sb.original_text,
            rewritten_text=sb.rewritten_text,
            display_mode=sb.display_mode or "expanded",
            relevance_score=sb.relevance_score,
            sort_order=sb.sort_order,
            preserved=sb.preserved,
        )
        db.add(sel)

    for rr in source.relevance_rankings:
        new_rr = RelevanceRanking(
            ranking_id=f"rk_{uuid.uuid4().hex[:8]}",
            version_id=version_id,
            bullet_id=rr.bullet_id,
            relevance_score=rr.relevance_score,
            selected_by_ai=rr.selected_by_ai,
        )
        db.add(new_rr)

    await db.flush()
    await db.refresh(version)
    return version


def compare_versions(
    version_a: ApplicationVersion,
    version_b: ApplicationVersion,
) -> dict:
    """Compare two versions bullet-by-bullet. Returns diff structure."""
    from app.utils.date_utils import order_selected_bullets_chronologically

    bullets_a = order_selected_bullets_chronologically(list(version_a.selected_bullets))
    bullets_b = order_selected_bullets_chronologically(list(version_b.selected_bullets))

    summary_differs = (version_a.summary_text or "") != (version_b.summary_text or "")
    bullet_diffs = []
    max_len = max(len(bullets_a), len(bullets_b))

    for i in range(max_len):
        sa = bullets_a[i] if i < len(bullets_a) else None
        sb = bullets_b[i] if i < len(bullets_b) else None
        differs = False
        va_src, va_txt, vb_src, vb_txt = None, None, None, None
        role_c, role_t = "", ""

        if sa:
            role_c, role_t = sa.role_company, sa.role_title
            va_src, va_txt = sa.source_bullet_id, sa.rewritten_text
        if sb:
            if not role_c:
                role_c, role_t = sb.role_company, sb.role_title
            vb_src, vb_txt = sb.source_bullet_id, sb.rewritten_text

        if sa and sb:
            differs = va_src != vb_src or (va_txt or "").strip() != (vb_txt or "").strip()
        elif sa or sb:
            differs = True

        bullet_diffs.append({
            "slot_index": i,
            "role_company": role_c,
            "role_title": role_t,
            "version_a_source_bullet_id": va_src,
            "version_a_rewritten_text": va_txt,
            "version_b_source_bullet_id": vb_src,
            "version_b_rewritten_text": vb_txt,
            "differs": differs,
        })

    return {
        "version_a_id": version_a.version_id,
        "version_b_id": version_b.version_id,
        "summary_differs": summary_differs,
        "version_a_summary": version_a.summary_text,
        "version_b_summary": version_b.summary_text,
        "bullet_diffs": bullet_diffs,
    }


def build_ats_resume_sections(
    version: ApplicationVersion,
    *,
    bullet_source: str = "tailored",
) -> dict[str, str]:
    """
    Split resume into weighted ATS sections: summary, recent roles, older roles, skills.
    Roles ordered latest-first; first half of role groups = recent, remainder = older.
    """
    from collections import defaultdict

    from app.utils.date_utils import date_range_sort_key, order_selected_bullets_chronologically

    summary = (version.summary_text or "").strip()
    skills_parts: list[str] = []
    for comp in version.competencies or []:
        if isinstance(comp, dict) and not comp.get("omitted"):
            skills_parts.extend(comp.get("skills", []))
        elif hasattr(comp, "skills") and not getattr(comp, "omitted", False):
            skills_parts.extend(comp.skills)
    skills_text = " ".join(skills_parts)

    ordered = order_selected_bullets_chronologically(list(version.selected_bullets))
    grouped: dict[tuple[str, str], list] = defaultdict(list)
    for sb in ordered:
        grouped[(sb.role_company, sb.role_title)].append(sb)

    def _role_sort_key(item):
        (company, title), bullets = item
        y, m = date_range_sort_key(bullets[0].date_range)
        return (y, m, company, title)

    role_sorted = sorted(grouped.items(), key=_role_sort_key, reverse=True)
    n = len(role_sorted)
    mid = max(1, (n + 1) // 2) if n else 0

    def _bullet_text(sb: SelectedBullet) -> str:
        if bullet_source == "as_is":
            return sb.original_text or ""
        if sb.display_mode == "expanded":
            return sb.rewritten_text or ""
        condensed = (version.condensed_lines or {}).get(sb.role_company, "")
        return condensed or (sb.rewritten_text or "")

    recent_parts: list[str] = []
    older_parts: list[str] = []
    for i, (_, bullets) in enumerate(role_sorted):
        chunk = " ".join(_bullet_text(sb) for sb in bullets)
        if i < mid:
            recent_parts.append(chunk)
        else:
            older_parts.append(chunk)

    return {
        "summary": summary,
        "recent_bullets": " ".join(recent_parts).strip(),
        "older_bullets": " ".join(older_parts).strip(),
        "skills": skills_text,
    }


def _build_resume_content_from_version(
    version: ApplicationVersion,
    *,
    bullet_source: str = "tailored",
) -> str:
    """Build concatenated resume content for ATS scoring.

    bullet_source:
      - "tailored": use rewritten_text and AI condensed lines (default).
      - "as_is": use original bank text per bullet (no condensed one-liners).
    """
    from app.utils.date_utils import order_selected_bullets_chronologically

    parts = [version.summary_text or ""]
    for sb in order_selected_bullets_chronologically(list(version.selected_bullets)):
        if bullet_source == "as_is":
            parts.append(sb.original_text or "")
            continue
        if sb.display_mode == "expanded":
            parts.append(sb.rewritten_text or "")
        else:
            condensed = version.condensed_lines.get(sb.role_company, "")
            if condensed:
                parts.append(condensed)
            else:
                parts.append(sb.rewritten_text or "")
    for comp in version.competencies or []:
        if isinstance(comp, dict) and not comp.get("omitted"):
            parts.extend(comp.get("skills", []))
        elif hasattr(comp, "skills") and not getattr(comp, "omitted", False):
            parts.extend(comp.skills)
    return " ".join(parts)
