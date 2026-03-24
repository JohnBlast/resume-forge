"""Application API routes."""

from __future__ import annotations

from datetime import datetime, timezone, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.application import (
    ApplicationCreate,
    ApplicationReorderRequest,
    ApplicationResponse,
    ApplicationUpdate,
)
from app.schemas.llm_usage import LlmUsageEventOut, LlmUsageSummaryOut
from app.services.llm_usage_service import list_llm_usage_for_application
from app.services.application_service import (
    create_application,
    get_application,
    list_applications,
    reorder_applications,
    update_application,
    delete_application,
)

router = APIRouter(prefix="/api/applications", tags=["applications"])

STALE_DAYS = 14


def _latest_version_id(app) -> str | None:
    versions = getattr(app, "versions", None) or []
    if not versions:
        return None
    latest = max(versions, key=lambda v: v.version_number)
    return latest.version_id


@router.get("", response_model=list[ApplicationResponse])
async def list_apps(
    db: AsyncSession = Depends(get_db),
    archived: bool = Query(False, description="Include archived applications"),
):
    """List applications (dashboard). Default excludes archived. Includes still_active: False if not updated in 14+ days."""
    apps = await list_applications(db, include_archived=archived)
    cutoff = datetime.now(timezone.utc) - timedelta(days=STALE_DAYS)

    def _still_active(updated):
        if updated is None:
            return False
        ts = updated.replace(tzinfo=timezone.utc) if updated.tzinfo is None else updated
        return ts >= cutoff

    return [
        ApplicationResponse(
            application_id=a.application_id,
            company_name=a.company_name,
            role_title=a.role_title,
            status=a.status,
            is_archived=a.is_archived,
            include_early_careers=getattr(a, "include_early_careers", True),
            resume_excluded_positions=getattr(a, "resume_excluded_positions", None) or [],
            jd_text=a.jd_text,
            dynamic_prompt=a.dynamic_prompt,
            company_profile=a.company_profile,
            latest_hr_score=a.latest_hr_score,
            latest_ats_score=a.latest_ats_score,
            sort_order=getattr(a, "sort_order", 0),
            latest_version_id=_latest_version_id(a),
            created_at=a.created_at,
            updated_at=a.updated_at,
            status_updated_at=getattr(a, "status_updated_at", None),
            still_active=_still_active(a.updated_at),
            use_baseline_comparison=getattr(a, "use_baseline_comparison", False),
            baseline_hr_report=getattr(a, "baseline_hr_report", None),
            baseline_comparison_snapshot=getattr(a, "baseline_comparison_snapshot", None),
            selected_resume_source=getattr(a, "selected_resume_source", None),
        )
        for a in apps
    ]


@router.post("", response_model=ApplicationResponse)
async def create_app(data: ApplicationCreate, db: AsyncSession = Depends(get_db)):
    """Create a new application."""
    app = await create_application(db, data)
    await db.commit()
    return ApplicationResponse.model_validate(app)


@router.get("/{application_id}/llm-usage", response_model=LlmUsageSummaryOut)
async def get_llm_usage(application_id: str, db: AsyncSession = Depends(get_db)):
    """LLM call counts and estimated cost for this application (logged server-side)."""
    data = await list_llm_usage_for_application(db, application_id)
    if data.get("error") == "not_found":
        raise HTTPException(status_code=404, detail="Application not found")
    return LlmUsageSummaryOut(
        application_id=data["application_id"],
        total_calls=data["total_calls"],
        total_cost_usd=data["total_cost_usd"],
        events=[LlmUsageEventOut(**e) for e in data["events"]],
    )


@router.get("/{application_id}", response_model=ApplicationResponse)
async def read_app(application_id: str, db: AsyncSession = Depends(get_db)):
    """Get an application."""
    app = await get_application(db, application_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    return ApplicationResponse.model_validate(app)


@router.put("/{application_id}", response_model=ApplicationResponse)
async def update_app(
    application_id: str,
    data: ApplicationUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Update an application."""
    app = await update_application(db, application_id, data)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    await db.commit()
    return ApplicationResponse.model_validate(app)


@router.post("/reorder", status_code=204)
async def reorder_apps(
    data: ApplicationReorderRequest,
    db: AsyncSession = Depends(get_db),
):
    """Reorder applications within a Kanban column. application_ids is the new order (top to bottom)."""
    await reorder_applications(db, data.status, data.application_ids)
    await db.commit()


@router.delete("/{application_id}", status_code=204)
async def remove_app(application_id: str, db: AsyncSession = Depends(get_db)):
    """Delete an application."""
    ok = await delete_application(db, application_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Application not found")
    await db.commit()
