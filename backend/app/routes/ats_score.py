"""ATS score API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.ats_score import ATSResult
from app.scoring.ats_scorer import compute_score_for_version
from app.services.application_service import get_application
from app.services.version_service import (
    get_version,
    _build_resume_content_from_version,
    build_ats_resume_sections,
)

router = APIRouter(prefix="/api/applications", tags=["ats-score"])


@router.get("/{application_id}/versions/{version_id}/ats-score")
async def get_ats_score(
    application_id: str,
    version_id: str,
    bullet_source: str = Query(
        "tailored",
        description='Use "tailored" for rewritten bullets, "as_is" for original bank text only.',
    ),
    db: AsyncSession = Depends(get_db),
):
    """
    Compute ATS keyword score for a version. Real-time recalculation during curation.
    No LLM call — pure NLP.
    """
    if bullet_source not in ("tailored", "as_is"):
        raise HTTPException(
            status_code=400,
            detail='bullet_source must be "tailored" or "as_is"',
        )
    app = await get_application(db, application_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    if not app.jd_text:
        raise HTTPException(status_code=400, detail="No job description. Generate first.")
    version = await get_version(db, application_id, version_id)
    if not version:
        raise HTTPException(status_code=404, detail="Version not found")
    resume_content = _build_resume_content_from_version(version, bullet_source=bullet_source)
    sections = build_ats_resume_sections(version, bullet_source=bullet_source)
    result = compute_score_for_version(app.jd_text, resume_content, sections)
    return {
        "score": result.final_score or result.score,
        "keyword_score": result.keyword_score,
        "semantic_score": result.semantic_score,
        "final_score": result.final_score or result.score,
        "matched_keywords": result.matched_keywords,
        "missing_keywords": result.missing_keywords,
        "keyword_locations": result.keyword_locations,
    }
