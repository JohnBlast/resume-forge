"""User profile schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


class UserProfileBase(BaseModel):
    full_name: str
    location: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    linkedin_url: Optional[str] = None
    target_titles: list[str] = Field(default_factory=list)
    target_industries: list[str] = Field(default_factory=list)
    seniority_level: str = "IC"
    employment_type: str = "Full-time"
    emphasis_skills: list[str] = Field(default_factory=list)
    exclusions: list[str] = Field(default_factory=list)
    preferred_tone: str = "Formal"
    max_bullets_per_role: int = 5
    min_bullets_per_role: int = Field(default=3, ge=1, le=10)
    page_limit: int = Field(default=2, ge=1, le=10)
    bullet_preserve_threshold: Optional[int] = None
    static_prompt: Optional[str] = None
    export_doc_title_template: Optional[str] = Field(
        default=None,
        max_length=256,
        description="Google Doc export title; placeholders like <FirstName_LastName>, <JobRole>",
    )
    qa_tone_source: Literal["writing_sample", "preset"] = "preset"
    qa_tone_preset: Optional[str] = None
    qa_writing_sample: Optional[str] = None
    qa_tone_profile: Optional[dict[str, Any]] = None


class UserProfileCreate(UserProfileBase):
    profile_id: Optional[str] = None  # Ignored; single-user uses default

    @model_validator(mode="after")
    def min_max_bullets(self):
        if self.min_bullets_per_role > self.max_bullets_per_role:
            raise ValueError("min_bullets_per_role cannot exceed max_bullets_per_role")
        return self

    @model_validator(mode="after")
    def qa_tone_writing_sample(self):
        if self.qa_tone_source == "writing_sample":
            ws = (self.qa_writing_sample or "").strip()
            if len(ws) < 50:
                raise ValueError(
                    "qa_writing_sample must be at least 50 characters when qa_tone_source is writing_sample"
                )
        return self


class UserProfileUpdate(BaseModel):
    full_name: Optional[str] = None
    location: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    linkedin_url: Optional[str] = None
    target_titles: Optional[list] = None
    target_industries: Optional[list] = None
    seniority_level: Optional[str] = None
    employment_type: Optional[str] = None
    emphasis_skills: Optional[list] = None
    exclusions: Optional[list] = None
    preferred_tone: Optional[str] = None
    max_bullets_per_role: Optional[int] = None
    min_bullets_per_role: Optional[int] = Field(default=None, ge=1, le=10)
    page_limit: Optional[int] = Field(default=None, ge=1, le=10)
    bullet_preserve_threshold: Optional[int] = None
    static_prompt: Optional[str] = None
    export_doc_title_template: Optional[str] = Field(default=None, max_length=256)
    qa_tone_source: Optional[Literal["writing_sample", "preset"]] = None
    qa_tone_preset: Optional[str] = None
    qa_writing_sample: Optional[str] = None
    qa_tone_profile: Optional[dict[str, Any]] = None


class UserProfileResponse(UserProfileBase):
    model_config = ConfigDict(from_attributes=True)

    profile_id: str
    created_at: datetime
    updated_at: datetime
    baseline_original_filename: Optional[str] = None
