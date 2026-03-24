"""Bullet bank schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class BulletBankEntryBase(BaseModel):
    company: str
    job_title: str
    date_range_start: Optional[str] = None
    date_range_end: Optional[str] = None
    start_month: Optional[int] = None  # 1-12
    start_year: Optional[int] = None
    end_month: Optional[int] = None  # 1-12, null = Present
    end_year: Optional[int] = None
    bullet_text: str
    early_career: bool = False
    city: Optional[str] = None
    country: Optional[str] = None
    product: Optional[str] = None


class BulletBankEntryCreate(BulletBankEntryBase):
    bullet_id: Optional[str] = None  # Auto-generated if omitted
    import_source: str = "manual"


class BulletBankEntryUpdate(BaseModel):
    company: Optional[str] = None
    job_title: Optional[str] = None
    date_range_start: Optional[str] = None
    date_range_end: Optional[str] = None
    start_month: Optional[int] = None
    start_year: Optional[int] = None
    end_month: Optional[int] = None
    end_year: Optional[int] = None
    bullet_text: Optional[str] = None
    early_career: Optional[bool] = None
    city: Optional[str] = None
    country: Optional[str] = None
    product: Optional[str] = None


class BulletBankEntryResponse(BulletBankEntryBase):
    model_config = ConfigDict(from_attributes=True)

    bullet_id: str
    import_source: str
    created_at: datetime
    updated_at: datetime


class BulletBankImportResult(BaseModel):
    imported_count: int
    rejected_count: int
    errors: list[dict] = Field(default_factory=list)


class GenerateSamplesRequest(BaseModel):
    company: str
    job_title: str
    date_range: Optional[str] = None
    count: int = Field(default=5, ge=1, le=15)


class GenerateSamplesResponse(BaseModel):
    bullets: list[str]
    created_count: int


class BulkAddRequest(BaseModel):
    company: str
    job_title: str
    date_range: Optional[str] = None
    city: Optional[str] = None
    country: Optional[str] = None
    product: Optional[str] = None
    bullet_lines: list[str] = Field(..., min_length=1)


class BulkUpdateRequest(BaseModel):
    bullet_ids: list[str] = Field(..., min_length=1)
    company: Optional[str] = None
    job_title: Optional[str] = None
    date_range_start: Optional[str] = None
    date_range_end: Optional[str] = None
    start_month: Optional[int] = None
    start_year: Optional[int] = None
    end_month: Optional[int] = None
    end_year: Optional[int] = None
    city: Optional[str] = None
    country: Optional[str] = None
    product: Optional[str] = None
    early_career: Optional[bool] = None


class BulkDeleteRequest(BaseModel):
    bullet_ids: list[str] = Field(..., min_length=1)
