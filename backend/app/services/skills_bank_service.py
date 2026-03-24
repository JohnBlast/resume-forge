"""Skills bank service — CRUD for skills with categories."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.skills_bank import SkillsBankEntry
from app.schemas.skills_bank import SkillsBankEntryCreate, SkillsBankEntryUpdate
from app.services.profile_service import PROFILE_ID


async def get_skills(db: AsyncSession) -> list[SkillsBankEntry]:
    """List all skills, grouped by category."""
    result = await db.execute(
        select(SkillsBankEntry)
        .where(SkillsBankEntry.profile_id == PROFILE_ID)
        .order_by(SkillsBankEntry.category, SkillsBankEntry.skill_name)
    )
    return list(result.scalars().all())


async def get_skill(db: AsyncSession, skill_id: str) -> SkillsBankEntry | None:
    """Get a single skill by ID."""
    result = await db.execute(
        select(SkillsBankEntry).where(
            SkillsBankEntry.skill_id == skill_id,
            SkillsBankEntry.profile_id == PROFILE_ID,
        )
    )
    return result.scalar_one_or_none()


async def create_skill(db: AsyncSession, data: SkillsBankEntryCreate) -> SkillsBankEntry:
    """Add a skill."""
    skill = SkillsBankEntry(
        skill_id=data.skill_id or f"s_{uuid.uuid4().hex[:8]}",
        profile_id=PROFILE_ID,
        skill_name=data.skill_name,
        category=data.category,
    )
    db.add(skill)
    await db.flush()
    await db.refresh(skill)
    return skill


async def update_skill(
    db: AsyncSession, skill_id: str, data: SkillsBankEntryUpdate
) -> SkillsBankEntry | None:
    """Update a skill."""
    skill = await get_skill(db, skill_id)
    if not skill:
        return None
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(skill, k, v)
    await db.flush()
    await db.refresh(skill)
    return skill


async def delete_skill(db: AsyncSession, skill_id: str) -> bool:
    """Delete a skill."""
    skill = await get_skill(db, skill_id)
    if not skill:
        return False
    await db.delete(skill)
    await db.flush()
    return True
