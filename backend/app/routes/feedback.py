"""User feedback events API."""

from __future__ import annotations

from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.services.feedback_service import record_feedback_event

router = APIRouter(prefix="/api/feedback", tags=["feedback"])


class FeedbackEventRequest(BaseModel):
    event_type: str = Field(..., max_length=64)
    payload: dict = Field(default_factory=dict)


@router.post("/events")
async def post_feedback_event(
    body: FeedbackEventRequest,
    db: AsyncSession = Depends(get_db),
):
    if not body.event_type.strip():
        raise HTTPException(status_code=400, detail="event_type is required")
    await record_feedback_event(db, body.event_type.strip(), body.payload)
    return {"ok": True}
