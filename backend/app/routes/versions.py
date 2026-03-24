"""Version routes — list, get, manual save, compare, revert."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from collections import defaultdict

from app.database import get_db
from app.schemas.application import (
    VersionSaveRequest,
    VersionSummarySchema,
    VersionDetailSchema,
    VersionCompareResponse,
    SelectedBulletSchema,
    RelevanceRankingSchema,
)
from app.services.application_service import get_application
from app.utils.date_utils import date_range_sort_key
from app.services.version_service import (
    list_versions,
    get_version,
    get_role_metadata_from_bank,
    resolve_role_metadata,
    manual_save,
    revert_to_version,
    compare_versions,
)
from app.utils.tailoring import bullet_tailoring_changed

router = APIRouter(prefix="/api/applications", tags=["versions"])


async def _version_to_detail_schema(
    db: AsyncSession,
    application_id: str,
    version,
) -> VersionDetailSchema:
    """Serialize a loaded ApplicationVersion (with selected_bullets, rankings, hr_report) to API schema."""
    source_ids = [sb.source_bullet_id for sb in version.selected_bullets]
    bank_map = await get_role_metadata_from_bank(db, source_ids)
    selected_list = sorted(
        version.selected_bullets,
        key=lambda x: (x.role_company, x.role_title, x.sort_order or 0),
    )
    grouped: dict[tuple[str, str], list] = defaultdict(list)
    for sb in selected_list:
        rc, rt, _, _, _ = resolve_role_metadata(sb, bank_map)
        grouped[(rc, rt)].append(sb)

    def _role_sort_key(item):
        (company, title), bl = item
        y, m = date_range_sort_key(bl[0].date_range)
        return (y, m, company, title)

    selected: list = []
    for (company, title), bl in sorted(grouped.items(), key=_role_sort_key, reverse=True):
        selected.extend(bl)
    return VersionDetailSchema(
        version_id=version.version_id,
        version_number=version.version_number,
        trigger=version.trigger,
        summary_text=version.summary_text,
        competencies=version.competencies or [],
        role_display_modes=version.role_display_modes or {},
        condensed_lines=version.condensed_lines or {},
        selected_bullets=[
            SelectedBulletSchema(
                selected_bullet_id=sb.selected_bullet_id,
                source_bullet_id=sb.source_bullet_id,
                role_company=rc,
                role_title=rt,
                role_city=rcity,
                role_country=rcountry,
                role_product=rprod,
                date_range=sb.date_range,
                original_text=sb.original_text,
                rewritten_text=sb.rewritten_text,
                relevance_score=sb.relevance_score,
                display_mode=sb.display_mode or "expanded",
                matched_jd_requirements=[],
                checker_status=sb.checker_status,
                checker_flag_reason=sb.checker_flag_reason,
                nli_entailment_score=sb.nli_entailment_score,
                preserved=sb.preserved,
                tailoring_changed=bullet_tailoring_changed(sb.original_text, sb.rewritten_text),
            )
            for sb in selected
            for rc, rt, rcity, rcountry, rprod in [resolve_role_metadata(sb, bank_map)]
        ],
        relevance_rankings=[
            RelevanceRankingSchema(
                bullet_id=rr.bullet_id,
                relevance_score=int(round(float(rr.relevance_score or 0))),
                selected_by_ai=rr.selected_by_ai,
            )
            for rr in version.relevance_rankings
        ],
        ats_score=version.ats_score,
        created_at=version.created_at,
        export_doc_url=version.export_doc_url,
        checker_results=version.checker_results,
        hr_report={
            "overall_score": version.hr_report.overall_score,
            "category_scores": version.hr_report.category_scores,
            "gaps": version.hr_report.gaps,
            "recommendations": version.hr_report.recommendations,
            "overall_recommendation": version.hr_report.overall_recommendation,
            "recommendation_rationale": version.hr_report.recommendation_rationale,
        }
        if version.hr_report
        else None,
    )


@router.get("/{application_id}/versions", response_model=list[VersionSummarySchema])
async def list_app_versions(
    application_id: str,
    db: AsyncSession = Depends(get_db),
):
    """List all versions for an application, newest first."""
    app = await get_application(db, application_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    versions = await list_versions(db, application_id)
    return [
        VersionSummarySchema(
            version_id=v.version_id,
            version_number=v.version_number,
            trigger=v.trigger,
            created_at=v.created_at,
            ats_score=v.ats_score,
            export_doc_url=v.export_doc_url,
        )
        for v in versions
    ]


# Compare must be before {version_id} so "compare" is not captured as version_id
@router.get("/{application_id}/versions/compare", response_model=VersionCompareResponse)
async def compare_app_versions(
    application_id: str,
    version_a_id: str = Query(...),
    version_b_id: str = Query(...),
    db: AsyncSession = Depends(get_db),
):
    """Compare two versions bullet-by-bullet."""
    va = await get_version(db, application_id, version_a_id)
    vb = await get_version(db, application_id, version_b_id)
    if not va:
        raise HTTPException(status_code=404, detail=f"Version {version_a_id} not found")
    if not vb:
        raise HTTPException(status_code=404, detail=f"Version {version_b_id} not found")

    result = compare_versions(va, vb)
    return VersionCompareResponse(**result)


@router.get("/{application_id}/versions/{version_id}", response_model=VersionDetailSchema)
async def get_app_version(
    application_id: str,
    version_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get a single version with full content."""
    version = await get_version(db, application_id, version_id)
    if not version:
        raise HTTPException(status_code=404, detail="Version not found")
    return await _version_to_detail_schema(db, application_id, version)


@router.post("/{application_id}/versions", response_model=VersionDetailSchema)
async def save_version(
    application_id: str,
    data: VersionSaveRequest,
    db: AsyncSession = Depends(get_db),
):
    """Manual save: create new version from current editor state."""
    try:
        version = await manual_save(db, application_id, data)
        await db.commit()
        full = await get_version(db, application_id, version.version_id)
        if not full:
            raise HTTPException(status_code=500, detail="Version save succeeded but could not reload")
        return await _version_to_detail_schema(db, application_id, full)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/{application_id}/versions/{version_id}/bullets/{selected_bullet_id}/dismiss-flag")
async def dismiss_checker_flag(
    application_id: str,
    version_id: str,
    selected_bullet_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Dismiss a checker flag after manual review. Sets checker_status to 'dismissed'."""
    version = await get_version(db, application_id, version_id)
    if not version:
        raise HTTPException(status_code=404, detail="Version not found")
    sb = next(
        (b for b in version.selected_bullets if b.selected_bullet_id == selected_bullet_id),
        None,
    )
    if not sb:
        raise HTTPException(status_code=404, detail="Bullet not found")
    sb.checker_status = "dismissed"
    sb.checker_flag_reason = None
    await db.commit()
    return {"status": "dismissed"}


@router.post("/{application_id}/versions/from/{source_version_id}/revert", response_model=VersionSummarySchema)
async def revert_version(
    application_id: str,
    source_version_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Revert: create new version by copying content from an older version."""
    try:
        version = await revert_to_version(db, application_id, source_version_id)
        await db.commit()
        return VersionSummarySchema(
            version_id=version.version_id,
            version_number=version.version_number,
            trigger=version.trigger,
            created_at=version.created_at,
            ats_score=version.ats_score,
            export_doc_url=version.export_doc_url,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
