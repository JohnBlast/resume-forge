"""HR reviewer route — POST /api/applications/{id}/versions/{version_id}/review."""

import logging

from anthropic import APIConnectionError, APIStatusError
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from pydantic import BaseModel

from app.database import get_db
from app.services.application_service import get_application
from app.services.profile_service import get_profile
from app.services.hr_reviewer_service import run_reviewer, run_reviewer_on_text
from app.services.hr_apply_service import apply_hr_recommendation
from app.services.version_service import get_version

log = logging.getLogger("resumeforge.reviewer")

router = APIRouter(prefix="/api/applications", tags=["hr_reviewer"])


class ApplyRecommendationBody(BaseModel):
    recommendation_index: int = 0
    selected_bullet_id: str


@router.post("/{application_id}/versions/{version_id}/apply-recommendation")
async def apply_recommendation(
    application_id: str,
    version_id: str,
    body: ApplyRecommendationBody,
    db: AsyncSession = Depends(get_db),
):
    """Apply one HR recommendation to a bullet via partial LLM edit (user-triggered)."""
    try:
        result = await apply_hr_recommendation(
            db,
            application_id,
            version_id,
            body.recommendation_index,
            body.selected_bullet_id,
        )
        await db.commit()
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except APIConnectionError:
        await db.rollback()
        raise HTTPException(status_code=502, detail="Could not connect to the AI service.")
    except APIStatusError as e:
        await db.rollback()
        raise HTTPException(status_code=502, detail=f"AI service error ({e.status_code}).")


@router.post("/{application_id}/versions/{version_id}/review")
async def review_version(
    application_id: str,
    version_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Run HR reviewer; persist HRReport, update latest_hr_score."""
    try:
        result = await run_reviewer(db, application_id, version_id)
        await db.commit()
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except APIConnectionError:
        log.warning("Anthropic API connection error during review for %s/%s", application_id, version_id)
        await db.rollback()
        raise HTTPException(status_code=502, detail="Could not connect to the AI service. Please check your connection and try again.")
    except APIStatusError as e:
        log.warning("Anthropic API error %d during review for %s/%s", e.status_code, application_id, version_id)
        await db.rollback()
        raise HTTPException(status_code=502, detail=f"AI service error ({e.status_code}). Please try again.")
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=str(e)) from e


@router.post("/{application_id}/versions/{version_id}/review-baseline")
async def review_baseline(
    application_id: str,
    version_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Run HR reviewer on the profile baseline resume text; persist on Application.baseline_hr_report."""
    app = await get_application(db, application_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    version = await get_version(db, application_id, version_id)
    if not version:
        raise HTTPException(status_code=404, detail="Version not found")
    profile = await get_profile(db)
    if not profile or not (profile.baseline_extracted_text or "").strip():
        raise HTTPException(
            status_code=400,
            detail="Upload a baseline resume in Settings → Profile first.",
        )
    try:
        result = await run_reviewer_on_text(db, application_id, profile.baseline_extracted_text)
        app.baseline_hr_report = result
        await db.commit()
        return result
    except ValueError as e:
        await db.rollback()
        msg = str(e)
        low = msg.lower()
        if "not found" in low:
            raise HTTPException(status_code=404, detail=msg) from e
        if "malformed" in low:
            raise HTTPException(status_code=502, detail=msg) from e
        raise HTTPException(status_code=400, detail=msg) from e
    except APIConnectionError:
        log.warning(
            "Anthropic API connection error during baseline review for %s/%s",
            application_id,
            version_id,
        )
        await db.rollback()
        raise HTTPException(
            status_code=502,
            detail="Could not connect to the AI service. Please check your connection and try again.",
        )
    except APIStatusError as e:
        log.warning(
            "Anthropic API error %d during baseline review for %s/%s",
            e.status_code,
            application_id,
            version_id,
        )
        await db.rollback()
        raise HTTPException(
            status_code=502,
            detail=f"AI service error ({e.status_code}). Please try again.",
        )
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=str(e)) from e
