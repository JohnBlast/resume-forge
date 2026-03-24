"""Seed API — load artificial bullet bank, skills, and preset resume for testing."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.database import get_db
from app.services.seed_service import seed_e2e_data, seed_test_data, reset_and_seed
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/api", tags=["seed"])


@router.post("/reset-and-seed")
async def reset_and_seed_endpoint(db: AsyncSession = Depends(get_db)):
    """
    Delete all data and load demo profile (Jordan Ellison) with bullets, skills, and sample application.
    Use when profile creation is stuck or you need a fresh start.
    """
    summary = await reset_and_seed(db)
    await db.commit()
    return summary


@router.post("/seed-test-data")
async def seed_test_data_endpoint(db: AsyncSession = Depends(get_db)):
    """
    Load artificial bullet bank (14 bullets), skills bank, few-shot examples,
    and a preset resume (Aurora Meridian Software application with pre-generated version).
    Idempotent: skips items that already exist.
    """
    summary = await seed_test_data(db)
    await db.commit()
    return summary


@router.post("/seed-e2e-data")
async def seed_e2e_data_endpoint(db: AsyncSession = Depends(get_db)):
    """
    Load e2e-scenarios dataset (John Herrera, 12 bullets, AI/FinTech PM).
    Idempotent: skips items that already exist.
    """
    summary = await seed_e2e_data(db)
    await db.commit()
    return summary
