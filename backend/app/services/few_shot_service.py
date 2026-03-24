"""Few-shot examples service — CRUD with default examples pre-populated."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.few_shot_example import FewShotExample
from app.services.profile_service import PROFILE_ID

DEFAULT_EXAMPLES = [
    {
        "weak_bullet": "Worked on improving the onboarding flow for new users.",
        "strong_bullet": "Redesigned self-serve onboarding and reduced median time-to-first-success from 18 minutes to 6 minutes (+62% completion), validated with a 6-week A/B test across 40K signups.",
    },
    {
        "weak_bullet": "Responsible for running experiments to see what customers liked.",
        "strong_bullet": "Prioritized a testing backlog tied to revenue: shipped 9 experiments in two quarters, yielding a +3.4% lift in paid conversion and a projected $1.1M ARR impact.",
    },
    {
        "weak_bullet": "The analytics dashboard was updated based on feedback from sales.",
        "strong_bullet": "Partnered with sales ops to rebuild pipeline health dashboards; cut weekly forecast prep from 6 hours to 45 minutes for 35 reps and improved forecast accuracy by 12 points.",
    },
    {
        "weak_bullet": "Helped build a platform used by internal teams for their projects.",
        "strong_bullet": "Launched an internal feature store with standardized feature definitions and access controls, enabling 8 product teams to ship model-backed features 3x faster with fewer data disputes.",
    },
    {
        "weak_bullet": "Led a project that went well and stakeholders were happy.",
        "strong_bullet": "Situation: enterprise deals stalled on security review. Task: define minimum viable audit artifacts. Action: shipped automated access logs + export workflow in 8 weeks. Result: unblocked $4.5M ARR in pipeline and cut review cycle time from 26 days to 9 days.",
    },
]


async def ensure_defaults(db: AsyncSession) -> None:
    """Pre-populate default few-shot examples if none exist (requires profile)."""
    from app.services.profile_service import get_profile
    profile = await get_profile(db)
    if not profile:
        return  # No profile yet; cannot add few-shot (FK)
    result = await db.execute(
        select(FewShotExample).where(FewShotExample.profile_id == PROFILE_ID).limit(1)
    )
    if result.scalar_one_or_none() is None:
        for ex in DEFAULT_EXAMPLES:
            few_shot = FewShotExample(
                example_id=f"ex_{uuid.uuid4().hex[:8]}",
                profile_id=PROFILE_ID,
                weak_bullet=ex["weak_bullet"],
                strong_bullet=ex["strong_bullet"],
            )
            db.add(few_shot)
        await db.flush()


async def get_examples(db: AsyncSession) -> list[FewShotExample]:
    """List all few-shot examples."""
    await ensure_defaults(db)
    result = await db.execute(
        select(FewShotExample)
        .where(FewShotExample.profile_id == PROFILE_ID)
        .order_by(FewShotExample.created_at)
    )
    return list(result.scalars().all())


async def get_example(db: AsyncSession, example_id: str) -> FewShotExample | None:
    """Get a single example."""
    result = await db.execute(
        select(FewShotExample).where(
            FewShotExample.example_id == example_id,
            FewShotExample.profile_id == PROFILE_ID,
        )
    )
    return result.scalar_one_or_none()


async def create_example(
    db: AsyncSession, weak_bullet: str, strong_bullet: str
) -> FewShotExample:
    """Add a few-shot example."""
    # Ensure profile exists (few_shot needs profile_id - we need profile first)
    ex = FewShotExample(
        example_id=f"ex_{uuid.uuid4().hex[:8]}",
        profile_id=PROFILE_ID,
        weak_bullet=weak_bullet,
        strong_bullet=strong_bullet,
    )
    db.add(ex)
    await db.flush()
    await db.refresh(ex)
    return ex


async def update_example(
    db: AsyncSession, example_id: str, weak_bullet: str | None, strong_bullet: str | None
) -> FewShotExample | None:
    """Update a few-shot example."""
    ex = await get_example(db, example_id)
    if not ex:
        return None
    if weak_bullet is not None:
        ex.weak_bullet = weak_bullet
    if strong_bullet is not None:
        ex.strong_bullet = strong_bullet
    await db.flush()
    await db.refresh(ex)
    return ex


async def delete_example(db: AsyncSession, example_id: str) -> bool:
    """Delete a few-shot example."""
    ex = await get_example(db, example_id)
    if not ex:
        return False
    await db.delete(ex)
    await db.flush()
    return True
