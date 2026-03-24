"""Consistency check route — POST /api/applications/{id}/versions/{version_id}/consistency-check."""

from anthropic import APIConnectionError, APIStatusError
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.services.consistency_check_service import run_consistency_check

router = APIRouter(prefix="/api/applications", tags=["consistency_check"])


@router.post("/{application_id}/versions/{version_id}/consistency-check")
async def consistency_check(
    application_id: str,
    version_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Regenerate with temp 0.5, compare bullet-by-bullet, return divergences."""
    try:
        result = await run_consistency_check(db, application_id, version_id)
        await db.commit()
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except (APIConnectionError, APIStatusError):
        await db.rollback()
        raise HTTPException(status_code=502, detail="Could not connect to the AI service. Please try again.")
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=str(e)) from e
