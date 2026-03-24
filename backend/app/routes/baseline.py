"""Baseline comparison — HR + ATS on baseline vs tailored, verdict."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.services.baseline_comparison_service import run_baseline_comparison

router = APIRouter(prefix="/api/applications", tags=["baseline"])


@router.post("/{application_id}/versions/{version_id}/baseline-comparison")
async def post_baseline_comparison(
    application_id: str,
    version_id: str,
    db: AsyncSession = Depends(get_db),
):
    """ATS + JD coverage comparison (no HR LLM). Persists snapshot on Application."""
    try:
        result = await run_baseline_comparison(db, application_id, version_id)
        await db.commit()
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
