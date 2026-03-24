"""Model config API — per-task LLM provider/model/temperature overrides."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.services.model_config_service import (
    get_all_config,
    get_effective_config,
    update_overrides,
    reset_overrides,
)
from app.services.profile_service import get_profile

router = APIRouter(prefix="/api/model-config", tags=["model-config"])


class TaskConfigResponse(BaseModel):
    provider: str
    model: str
    temperature: float
    max_tokens: int


class TaskConfigUpdate(BaseModel):
    provider: Optional[str] = None
    model: Optional[str] = None
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None


@router.get("")
async def get_config(db: AsyncSession = Depends(get_db)):
    """Get effective model config for all tasks (env defaults merged with profile overrides)."""
    config = await get_all_config(db)
    return config


@router.put("/{task}")
async def update_task_config(
    task: str,
    data: TaskConfigUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Update overrides for a specific task. Partial updates supported."""
    valid_tasks = {"generation", "checker", "reviewer", "bullet_improvement", "qa"}
    if task not in valid_tasks:
        raise HTTPException(status_code=400, detail=f"Invalid task. Must be one of: {valid_tasks}")
    profile = await get_profile(db)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile required. Complete onboarding first.")
    overrides = data.model_dump(exclude_unset=True)
    if "provider" in overrides and overrides["provider"] not in ("anthropic", "openai"):
        raise HTTPException(status_code=400, detail="Provider must be 'anthropic' or 'openai'")
    updated = await update_overrides(db, task, overrides)
    await db.commit()
    return updated


@router.post("/reset")
async def reset_config(
    db: AsyncSession = Depends(get_db),
    task: Optional[str] = Query(None, description="Task to reset, or omit to reset all"),
):
    """Reset overrides for a task (or all tasks if task is omitted)."""
    profile = await get_profile(db)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile required. Complete onboarding first.")
    config = await reset_overrides(db, task)
    await db.commit()
    return config
