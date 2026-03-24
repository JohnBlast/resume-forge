"""Skills bank API routes."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.skills_bank import SkillsBankEntryCreate, SkillsBankEntryResponse, SkillsBankEntryUpdate
from app.services.skills_bank_service import create_skill, delete_skill, get_skill, get_skills, update_skill
from app.services.skills_suggestions import SKILL_SUGGESTIONS

router = APIRouter(prefix="/api/skills-bank", tags=["skills-bank"])


@router.get("/suggestions")
async def get_suggestions(db: AsyncSession = Depends(get_db)):
    """
    Return skill suggestions grouped by category, excluding skills the user already has.
    """
    existing_skills = await get_skills(db)
    existing_names = {s.skill_name for s in existing_skills}
    result = {}
    for category, skills in SKILL_SUGGESTIONS.items():
        available = [s for s in skills if s not in existing_names]
        if available:
            result[category] = available
    return result


@router.get("", response_model=list[SkillsBankEntryResponse])
async def list_skills(db: AsyncSession = Depends(get_db)):
    """List all skills."""
    skills = await get_skills(db)
    return [SkillsBankEntryResponse.model_validate(s) for s in skills]


@router.post("", response_model=SkillsBankEntryResponse)
async def add_skill(data: SkillsBankEntryCreate, db: AsyncSession = Depends(get_db)):
    """Add a skill."""
    skill = await create_skill(db, data)
    await db.commit()
    return SkillsBankEntryResponse.model_validate(skill)


@router.get("/{skill_id}", response_model=SkillsBankEntryResponse)
async def read_skill(skill_id: str, db: AsyncSession = Depends(get_db)):
    """Get a single skill."""
    skill = await get_skill(db, skill_id)
    if not skill:
        raise HTTPException(status_code=404, detail="Skill not found")
    return SkillsBankEntryResponse.model_validate(skill)


@router.put("/{skill_id}", response_model=SkillsBankEntryResponse)
async def edit_skill(
    skill_id: str,
    data: SkillsBankEntryUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Update a skill."""
    skill = await update_skill(db, skill_id, data)
    if not skill:
        raise HTTPException(status_code=404, detail="Skill not found")
    await db.commit()
    return SkillsBankEntryResponse.model_validate(skill)


@router.delete("/{skill_id}", status_code=204)
async def remove_skill(skill_id: str, db: AsyncSession = Depends(get_db)):
    """Delete a skill."""
    ok = await delete_skill(db, skill_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Skill not found")
    await db.commit()
