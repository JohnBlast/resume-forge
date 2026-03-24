"""Common schema types and base classes."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict


class BaseSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class ErrorResponse(BaseModel):
    error: str
    detail: Optional[str] = None


class ExtractedJDRequirementsSchema(BaseModel):
    explicit_requirements: list[str] = []
    implicit_requirements: list[str] = []
    key_skills: list[str] = []
    seniority_signals: list[str] = []
    extracted_keywords: list[str] = []
    valued_adjacent_capabilities: list[str] = []
