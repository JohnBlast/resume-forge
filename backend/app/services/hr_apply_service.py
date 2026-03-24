"""Apply a single HR recommendation via partial LLM edit (bullet improvement)."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.bullet_improvement_service import improve_bullet
from app.services.version_service import get_version


async def apply_hr_recommendation(
    db: AsyncSession,
    application_id: str,
    version_id: str,
    recommendation_index: int,
    selected_bullet_id: str,
) -> dict:
    """
    Run one HR-suggested edit on a bullet using the bullet-improvement LLM.
    Requires an existing HR report on the version.
    """
    version = await get_version(db, application_id, version_id)
    if not version:
        raise ValueError("Version not found")
    hr = version.hr_report
    if not hr:
        raise ValueError("Run HR review first.")
    recs = hr.recommendations or []
    if recommendation_index < 0 or recommendation_index >= len(recs):
        raise ValueError("Invalid recommendation index")
    rec = recs[recommendation_index]
    if not isinstance(rec, dict):
        raise ValueError("Invalid recommendation data")
    instruction = (rec.get("exact_instruction") or rec.get("action") or "").strip()
    if not instruction:
        raise ValueError("This recommendation has no instruction text to apply")

    sb = next(
        (b for b in version.selected_bullets if b.selected_bullet_id == selected_bullet_id),
        None,
    )
    if not sb:
        raise ValueError("Selected bullet not found on this version")

    return await improve_bullet(
        db,
        application_id,
        version_id,
        selected_bullet_id,
        instructions=f"HR recommendation (priority {rec.get('priority', '')}): {instruction}",
    )
