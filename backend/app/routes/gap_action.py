"""HR gap actions — add suggested bullet, verify gap addressed (optional LLM)."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.application import VersionSummarySchema
from app.services.gap_action_service import add_bullet_from_gap, verify_gap_addressed

router = APIRouter(prefix="/api/applications", tags=["gap_action"])


class AddBulletFromGapRequest(BaseModel):
    gap_index: Optional[int] = None
    bullet_id: Optional[str] = None
    placement_role_company: Optional[str] = None
    placement_role_title: Optional[str] = None
    placement_date_range: Optional[str] = None
    resume_bullet_text: Optional[str] = Field(
        default=None,
        description="Resume wording; also used to create a new bank bullet when the gap has no suggestion.",
    )

    @model_validator(mode="after")
    def require_gap_or_bullet(self):
        has_bullet = bool(self.bullet_id and self.bullet_id.strip())
        has_gap = self.gap_index is not None
        if not has_bullet and not has_gap:
            raise ValueError("Provide gap_index and/or bullet_id")
        return self


class VerifyGapAddressedRequest(BaseModel):
    gap_index: int = Field(..., ge=0)
    bullet_text: Optional[str] = None


class VerifyGapAddressedResponse(BaseModel):
    addressed: bool
    reason: str


@router.post(
    "/{application_id}/versions/{version_id}/add-bullet-from-gap",
    response_model=VersionSummarySchema,
)
async def add_bullet_from_gap_endpoint(
    application_id: str,
    version_id: str,
    data: AddBulletFromGapRequest,
    db: AsyncSession = Depends(get_db),
):
    """Append a bank bullet from an HR gap (or by bullet_id) to recommendations; new version."""
    try:
        bid = data.bullet_id.strip() if data.bullet_id else None
        version = await add_bullet_from_gap(
            db,
            application_id,
            version_id,
            gap_index=data.gap_index,
            bullet_id=bid,
            placement_role_company=data.placement_role_company,
            placement_role_title=data.placement_role_title,
            placement_date_range=data.placement_date_range,
            resume_bullet_text=data.resume_bullet_text,
        )
        await db.commit()
        return VersionSummarySchema(
            version_id=version.version_id,
            version_number=version.version_number,
            trigger=version.trigger,
            created_at=version.created_at,
            ats_score=version.ats_score,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=str(e)) from e


@router.post(
    "/{application_id}/versions/{version_id}/verify-gap-addressed",
    response_model=VerifyGapAddressedResponse,
)
async def verify_gap_addressed_endpoint(
    application_id: str,
    version_id: str,
    data: VerifyGapAddressedRequest,
    db: AsyncSession = Depends(get_db),
):
    """Optional LLM: does bullet text address the gap's JD requirement?"""
    try:
        result = await verify_gap_addressed(
            db,
            application_id,
            version_id,
            data.gap_index,
            bullet_text=data.bullet_text,
        )
        return VerifyGapAddressedResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e
