"""Persist user feedback events."""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user_feedback import UserFeedbackEvent


async def record_feedback_event(
    db: AsyncSession,
    event_type: str,
    payload: dict,
) -> None:
    db.add(
        UserFeedbackEvent(
            event_id=f"fb_{uuid.uuid4().hex[:12]}",
            event_type=event_type[:64],
            payload=payload or {},
        )
    )
