"""Few-shot examples API routes."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.few_shot import FewShotExampleCreate, FewShotExampleResponse, FewShotExampleUpdate
from app.services.few_shot_service import (
    create_example,
    delete_example,
    get_example,
    get_examples,
    update_example,
)

router = APIRouter(prefix="/api/few-shot-examples", tags=["few-shot"])


@router.get("", response_model=list[FewShotExampleResponse])
async def list_examples(db: AsyncSession = Depends(get_db)):
    """List all few-shot examples. Pre-populated with defaults after onboarding."""
    examples = await get_examples(db)
    return [FewShotExampleResponse.model_validate(e) for e in examples]


@router.post("", response_model=FewShotExampleResponse)
async def add_example(data: FewShotExampleCreate, db: AsyncSession = Depends(get_db)):
    """Add a few-shot example."""
    ex = await create_example(db, data.weak_bullet, data.strong_bullet)
    await db.commit()
    return FewShotExampleResponse.model_validate(ex)


@router.get("/{example_id}", response_model=FewShotExampleResponse)
async def read_example(example_id: str, db: AsyncSession = Depends(get_db)):
    """Get a single few-shot example."""
    ex = await get_example(db, example_id)
    if not ex:
        raise HTTPException(status_code=404, detail="Example not found")
    return FewShotExampleResponse.model_validate(ex)


@router.put("/{example_id}", response_model=FewShotExampleResponse)
async def edit_example(
    example_id: str,
    data: FewShotExampleUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Update a few-shot example."""
    ex = await update_example(db, example_id, data.weak_bullet, data.strong_bullet)
    if not ex:
        raise HTTPException(status_code=404, detail="Example not found")
    await db.commit()
    return FewShotExampleResponse.model_validate(ex)


@router.delete("/{example_id}", status_code=204)
async def remove_example(example_id: str, db: AsyncSession = Depends(get_db)):
    """Delete a few-shot example."""
    ok = await delete_example(db, example_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Example not found")
    await db.commit()
