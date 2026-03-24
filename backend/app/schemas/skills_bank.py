"""Skills bank schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class SkillsBankEntryBase(BaseModel):
    skill_name: str
    category: str


class SkillsBankEntryCreate(SkillsBankEntryBase):
    skill_id: Optional[str] = None  # Auto-generated if omitted


class SkillsBankEntryUpdate(BaseModel):
    skill_name: Optional[str] = None
    category: Optional[str] = None


class SkillsBankEntryResponse(SkillsBankEntryBase):
    model_config = ConfigDict(from_attributes=True)

    skill_id: str
    created_at: datetime
    updated_at: datetime
