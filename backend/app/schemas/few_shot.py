"""Few-shot example schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class FewShotExampleBase(BaseModel):
    weak_bullet: str
    strong_bullet: str


class FewShotExampleCreate(FewShotExampleBase):
    pass


class FewShotExampleUpdate(BaseModel):
    weak_bullet: Optional[str] = None
    strong_bullet: Optional[str] = None


class FewShotExampleResponse(FewShotExampleBase):
    model_config = ConfigDict(from_attributes=True)

    example_id: str
    created_at: datetime
    updated_at: datetime
