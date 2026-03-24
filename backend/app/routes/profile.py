"""Profile API routes."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.profile import UserProfileCreate, UserProfileResponse, UserProfileUpdate
from app.services.baseline_service import delete_profile_baseline, save_profile_baseline
from app.services.profile_service import create_profile, get_profile, regenerate_static_prompt, update_profile

router = APIRouter(prefix="/api/profile", tags=["profile"])


@router.get("", response_model=Optional[UserProfileResponse])
async def read_profile(db: AsyncSession = Depends(get_db)):
    """Get the user profile. Returns null if not yet created (pre-onboarding)."""
    profile = await get_profile(db)
    if not profile:
        return None
    return UserProfileResponse.model_validate(profile)


@router.post("", response_model=UserProfileResponse)
async def create_profile_endpoint(data: UserProfileCreate, db: AsyncSession = Depends(get_db)):
    """Create the user profile (onboarding)."""
    existing = await get_profile(db)
    if existing:
        raise HTTPException(status_code=400, detail="Profile already exists. Use PUT to update.")
    try:
        profile = await create_profile(db, data)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    await db.commit()
    return UserProfileResponse.model_validate(profile)


@router.post("/regenerate-static-prompt")
async def regenerate_static_prompt_endpoint(db: AsyncSession = Depends(get_db)):
    """Regenerate static prompt from current profile fields and return it. Updates profile if it exists."""
    new_prompt, profile = await regenerate_static_prompt(db)
    if profile:
        await db.commit()
        return {"static_prompt": new_prompt, "profile": UserProfileResponse.model_validate(profile)}
    return {"static_prompt": new_prompt, "profile": None}


@router.post("/baseline")
async def upload_profile_baseline(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    """Upload global baseline resume (PDF or DOCX). Replaces any existing baseline."""
    filename = (file.filename or "").strip()
    lower = filename.lower()
    if not (lower.endswith(".pdf") or lower.endswith(".docx")):
        raise HTTPException(
            status_code=400, detail="Only .pdf and .docx files are supported."
        )
    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File too large. Maximum 10 MB.")
    try:
        profile = await save_profile_baseline(db, filename, content)
        await db.commit()
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    return {
        "original_filename": profile.baseline_original_filename,
        "extracted_text_preview": (profile.baseline_extracted_text or "")[:200],
    }


@router.delete("/baseline", status_code=204)
async def remove_profile_baseline(db: AsyncSession = Depends(get_db)):
    """Remove global baseline resume from disk and profile."""
    await delete_profile_baseline(db)
    await db.commit()


@router.put("", response_model=UserProfileResponse)
async def update_profile_endpoint(data: UserProfileUpdate, db: AsyncSession = Depends(get_db)):
    """Update the user profile."""
    try:
        profile = await update_profile(db, data)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found. Complete onboarding first.")
    await db.commit()
    return UserProfileResponse.model_validate(profile)
