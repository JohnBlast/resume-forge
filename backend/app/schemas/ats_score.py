"""ATS score schemas."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class ATSResult(BaseModel):
    score: int
    matched_keywords: list[str] = Field(default_factory=list)
    missing_keywords: list[str] = Field(default_factory=list)
    keyword_locations: Optional[dict] = None
    keyword_score: Optional[int] = None
    semantic_score: Optional[int] = None
    final_score: Optional[int] = None
