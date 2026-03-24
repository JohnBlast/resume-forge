"""Model config service — merge env defaults with profile overrides."""

from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.services.profile_service import get_profile

TASKS = [
    "generation",
    "checker",
    "reviewer",
    "bullet_improvement",
    "qa",
    "qa_classifier",
]

TASK_KEYS = {
    "generation": ("generation_provider", "generation_model", "generation_temperature", "generation_max_tokens"),
    "checker": ("checker_provider", "checker_model", "checker_temperature", "checker_max_tokens"),
    "reviewer": ("reviewer_provider", "reviewer_model", "reviewer_temperature", "reviewer_max_tokens"),
    "bullet_improvement": ("bullet_improvement_provider", "bullet_improvement_model", "bullet_improvement_temperature", "bullet_improvement_max_tokens"),
    "qa": ("qa_provider", "qa_model", "qa_temperature", "qa_max_tokens"),
    "qa_classifier": ("qa_classifier_provider", "qa_classifier_model", "qa_classifier_temperature", "qa_classifier_max_tokens"),
}

def _settings_to_task(settings: Any, task: str) -> dict[str, Any]:
    """Extract task config from Settings into {provider, model, temperature, max_tokens}."""
    keys = TASK_KEYS.get(task)
    if not keys:
        return {}
    s = settings
    return {
        "provider": getattr(s, keys[0], "anthropic"),
        "model": getattr(s, keys[1], ""),
        "temperature": float(getattr(s, keys[2], 0.3)),
        "max_tokens": int(getattr(s, keys[3], 4096)),
    }


async def get_effective_config(db: AsyncSession, task: str) -> dict[str, Any]:
    """Return env default merged with any profile override for the task."""
    settings = get_settings()
    base = _settings_to_task(settings, task)
    profile = await get_profile(db)
    if profile and profile.model_config_overrides:
        overrides = profile.model_config_overrides.get(task) or {}
        for k, v in overrides.items():
            if v is not None:
                base[k] = v
    return base


async def get_all_config(db: AsyncSession) -> dict[str, dict[str, Any]]:
    """Return effective config for all tasks."""
    result = {}
    for task in TASKS:
        result[task] = await get_effective_config(db, task)
    return result


async def update_overrides(
    db: AsyncSession,
    task: str,
    overrides: dict[str, Any],
) -> dict[str, Any]:
    """Update overrides for a task. Persists to profile.model_config_overrides."""
    profile = await get_profile(db)
    if not profile:
        raise ValueError("Profile required")
    current = dict(profile.model_config_overrides or {})
    task_overrides = dict(current.get(task) or {})
    for k in ("provider", "model", "temperature", "max_tokens"):
        if k in overrides and overrides[k] is not None:
            task_overrides[k] = overrides[k]
    current[task] = task_overrides
    profile.model_config_overrides = current
    await db.flush()
    await db.refresh(profile)
    return await get_effective_config(db, task)


async def reset_overrides(db: AsyncSession, task: str | None = None) -> dict[str, dict[str, Any]]:
    """Clear overrides for task (or all if task is None)."""
    profile = await get_profile(db)
    if not profile:
        raise ValueError("Profile required")
    current = dict(profile.model_config_overrides or {})
    if task:
        current.pop(task, None)
    else:
        current.clear()
    profile.model_config_overrides = current if current else None
    await db.flush()
    await db.refresh(profile)
    return await get_all_config(db)
