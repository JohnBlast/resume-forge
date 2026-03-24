"""Generation API routes."""

from __future__ import annotations

import asyncio
import logging

from anthropic import APIConnectionError, APIStatusError
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.application import (
    ExtractJdRequest,
    ExtractJdResponse,
    GenerateRequest,
    GenerateResponse,
)
from app.services.application_service import get_application
from app.services.generation_service import generate
from app.services.jd_extraction_service import extract_and_persist_jd_requirements

log = logging.getLogger("resumeforge.generation")

router = APIRouter(prefix="/api/applications", tags=["generation"])


@router.post("/{application_id}/extract", response_model=ExtractJdResponse)
async def extract_jd_requirements(
    application_id: str,
    data: ExtractJdRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Extract structured JD requirements only (optional before Generate).
    Persists ExtractedJDRequirements; Generate reuses when JD hash matches.
    """
    app = await get_application(db, application_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    if not data.jd_text or len(data.jd_text.strip()) < 10:
        raise HTTPException(status_code=400, detail="Please paste a job description to proceed.")
    app.jd_text = data.jd_text
    try:
        result = await extract_and_persist_jd_requirements(db, app, data.jd_text)
        await db.commit()
        return ExtractJdResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except APIConnectionError:
        raise HTTPException(
            status_code=502,
            detail="Could not connect to the AI service. Please check your connection and try again.",
        )
    except APIStatusError as e:
        raise HTTPException(
            status_code=502,
            detail=f"AI service error ({e.status_code}). Please try again.",
        )

# Limit to 5 concurrent generations to avoid overloading LLM APIs
_generation_semaphore = asyncio.Semaphore(5)
_generation_in_progress: set[str] = set()


@router.post("/{application_id}/generate", response_model=GenerateResponse)
async def generate_resume(
    application_id: str,
    data: GenerateRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Two-phase generation: extract JD requirements, then select/rewrite bullets.
    Persists ExtractedJDRequirements, ApplicationVersion, SelectedBullets, RelevanceRankings.
    Rejects if this application already has a generation in progress (avoids duplicate LLM cost).
    """
    if application_id in _generation_in_progress:
        raise HTTPException(
            status_code=409,
            detail="Generation already in progress for this application. Please wait.",
        )
    app = await get_application(db, application_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    if not data.jd_text or len(data.jd_text.strip()) < 10:
        raise HTTPException(status_code=400, detail="Please paste a job description to proceed.")
    word_count = len(data.jd_text.split())
    if word_count < 50:
        # Warn but allow - per PRD
        pass  # Frontend can show warning

    # Persist JD and optional fields immediately so they survive refresh during generation
    app.jd_text = data.jd_text
    app.dynamic_prompt = data.dynamic_prompt
    app.company_profile = data.company_profile
    await db.commit()

    _generation_in_progress.add(application_id)
    try:
        async with _generation_semaphore:
            result = await generate(
                db,
                application=app,
                jd_text=data.jd_text,
                dynamic_prompt=data.dynamic_prompt,
                company_profile=data.company_profile,
            )
        await db.commit()
        return GenerateResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except APIConnectionError:
        log.warning("Anthropic API connection error during generation for %s", application_id)
        raise HTTPException(
            status_code=502,
            detail="Could not connect to the AI service. Please check your internet connection and try again.",
        )
    except APIStatusError as e:
        log.warning("Anthropic API error %d during generation for %s", e.status_code, application_id)
        if e.status_code == 529:
            detail = "The AI service is temporarily overloaded. Please wait a moment and try again."
        elif e.status_code == 429:
            detail = "Rate limit reached. Please wait a minute before retrying."
        else:
            detail = f"AI service error ({e.status_code}). Please try again."
        raise HTTPException(status_code=502, detail=detail)
    finally:
        _generation_in_progress.discard(application_id)
