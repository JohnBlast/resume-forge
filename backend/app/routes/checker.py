"""Checker route — POST /api/applications/{id}/versions/{version_id}/check."""

import logging

from anthropic import APIConnectionError, APIStatusError
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.services.checker_service import run_checker

log = logging.getLogger("resumeforge.checker")

router = APIRouter(prefix="/api/applications", tags=["checker"])


@router.post("/{application_id}/versions/{version_id}/check")
async def check_version(
    application_id: str,
    version_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Run LLM checker + NLI in parallel; return combined flags."""
    try:
        result = await run_checker(db, application_id, version_id)
        await db.commit()
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except APIConnectionError:
        log.warning("Anthropic API connection error during check for %s/%s", application_id, version_id)
        await db.rollback()
        raise HTTPException(status_code=502, detail="Could not connect to the AI service. Please check your connection and try again.")
    except APIStatusError as e:
        log.warning("Anthropic API error %d during check for %s/%s", e.status_code, application_id, version_id)
        await db.rollback()
        raise HTTPException(status_code=502, detail=f"AI service error ({e.status_code}). Please try again.")
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=str(e)) from e
