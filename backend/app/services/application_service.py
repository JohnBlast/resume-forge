"""Application service — CRUD for job application workspaces."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import case, select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.application import Application
from app.services.profile_service import PROFILE_ID

from app.schemas.application import ApplicationCreate, ApplicationUpdate

STATUS_ORDER = {"Preparing": 0, "Applied": 1, "Interview": 2, "Rejected": 3}


async def list_applications(
    db: AsyncSession,
    *,
    include_archived: bool = False,
) -> list[Application]:
    """List applications for the user. Sorted by status, then sort_order, then updated_at."""
    status_order_expr = case(
        (Application.status == "Preparing", STATUS_ORDER["Preparing"]),
        (Application.status == "Applied", STATUS_ORDER["Applied"]),
        (Application.status == "Interview", STATUS_ORDER["Interview"]),
        (Application.status == "Rejected", STATUS_ORDER["Rejected"]),
        else_=99,
    )
    q = (
        select(Application)
        .options(selectinload(Application.versions))
        .where(Application.profile_id == PROFILE_ID)
        .order_by(status_order_expr, Application.sort_order, Application.updated_at.desc())
    )
    if not include_archived:
        q = q.where(Application.is_archived == False)  # noqa: E712
    result = await db.execute(q)
    return list(result.scalars().all())


async def get_application(db: AsyncSession, application_id: str) -> Application | None:
    """Get a single application by ID."""
    result = await db.execute(
        select(Application).where(
            Application.application_id == application_id,
            Application.profile_id == PROFILE_ID,
        )
    )
    return result.scalar_one_or_none()


async def create_application(db: AsyncSession, data: ApplicationCreate) -> Application:
    """Create a new application."""
    now = datetime.now(timezone.utc)
    app = Application(
        application_id=f"app_{uuid.uuid4().hex[:12]}",
        profile_id=PROFILE_ID,
        company_name=data.company_name,
        role_title=data.role_title,
        status="Preparing",
        status_updated_at=now,
    )
    db.add(app)
    await db.flush()
    await db.refresh(app)
    return app


async def update_application(
    db: AsyncSession, application_id: str, data: ApplicationUpdate
) -> Application | None:
    """Update an application."""
    app = await get_application(db, application_id)
    if not app:
        return None
    updates = data.model_dump(exclude_unset=True)
    if "status" in updates:
        app.status_updated_at = datetime.now(timezone.utc)
    for k, v in updates.items():
        setattr(app, k, v)
    await db.flush()
    await db.refresh(app)
    return app


async def delete_application(db: AsyncSession, application_id: str) -> bool:
    """Delete an application."""
    app = await get_application(db, application_id)
    if not app:
        return False
    await db.delete(app)
    await db.flush()
    return True


async def reorder_applications(
    db: AsyncSession,
    status: str,
    application_ids: list[str],
) -> None:
    """Update sort_order for applications in a status column to match the given order."""
    for i, app_id in enumerate(application_ids):
        app = await get_application(db, app_id)
        if app and app.status == status:
            app.sort_order = i
    await db.flush()
