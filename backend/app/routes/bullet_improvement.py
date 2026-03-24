"""Bullet improvement route — POST improve single bullet."""

from typing import Optional

from anthropic import APIConnectionError, APIStatusError
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.services.bullet_improvement_service import improve_bullet

router = APIRouter(prefix="/api/applications", tags=["bullet_improvement"])


class ImproveBulletRequest(BaseModel):
    selected_bullet_id: str
    instructions: Optional[str] = None


@router.post("/{application_id}/versions/{version_id}/improve-bullet")
async def improve_bullet_endpoint(
    application_id: str,
    version_id: str,
    data: ImproveBulletRequest,
    db: AsyncSession = Depends(get_db),
):
    """Improve a single bullet with AI. Optionally provide instructions (e.g. 'lead with revenue impact')."""
    try:
        result = await improve_bullet(
            db,
            application_id,
            version_id,
            data.selected_bullet_id,
            data.instructions,
        )
        await db.commit()
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except (APIConnectionError, APIStatusError):
        raise HTTPException(status_code=502, detail="Could not connect to the AI service. Please try again.")
