"""Rule-based application decision — no LLM."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.services.application_service import get_application
from app.services.decision_service import compute_application_decision
from app.services.version_service import get_version

router = APIRouter(prefix="/api/applications", tags=["decision"])


@router.post("/{application_id}/versions/{version_id}/decision")
async def post_decision(
    application_id: str,
    version_id: str,
    db: AsyncSession = Depends(get_db),
):
    """
    Return apply / apply_with_changes / do_not_apply from HR + ATS (rule-based).
    Does not call HR or checker — requires HR review to exist.
    """
    app = await get_application(db, application_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    version = await get_version(db, application_id, version_id)
    if not version:
        raise HTTPException(status_code=404, detail="Version not found")
    if not version.hr_report:
        raise HTTPException(
            status_code=400,
            detail="Run HR review on this version before requesting a decision.",
        )
    hr = version.hr_report
    hr_report_dict = {
        "gaps": hr.gaps or [],
        "overall_score": hr.overall_score,
        "recommendations": hr.recommendations or [],
    }
    decision, reason = compute_application_decision(
        ats_final_score=version.ats_score,
        hr_overall_score=hr.overall_score,
        hr_report=hr_report_dict,
    )
    return {
        "decision": decision,
        "reason": reason,
        "ats_score": version.ats_score,
        "hr_score": hr.overall_score,
    }
