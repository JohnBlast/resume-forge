"""Application and generation schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import ExtractedJDRequirementsSchema


class SelectedBulletSchema(BaseModel):
    selected_bullet_id: str
    source_bullet_id: str
    role_company: str
    role_title: str
    role_city: Optional[str] = None
    role_country: Optional[str] = None
    role_product: Optional[str] = None
    date_range: Optional[str] = None
    original_text: str
    rewritten_text: str
    relevance_score: Optional[int] = None

    @field_validator("relevance_score", mode="before")
    @classmethod
    def _coerce_relevance_score(cls, v: object) -> Optional[int]:
        if v is None:
            return None
        return int(round(float(v)))
    display_mode: str = "expanded"
    matched_jd_requirements: list[str] = Field(default_factory=list)
    checker_status: Optional[str] = None
    checker_flag_reason: Optional[str] = None
    nli_entailment_score: Optional[float] = None
    preserved: Optional[bool] = None
    tailoring_changed: bool = False


class CompetencyCategorySchema(BaseModel):
    category: str
    skills: list[str] = Field(default_factory=list)
    omitted: bool = False


class RelevanceRankingSchema(BaseModel):
    bullet_id: str
    relevance_score: int
    selected_by_ai: bool = False


class ATSResultSchema(BaseModel):
    score: int
    matched_keywords: list[str] = Field(default_factory=list)
    missing_keywords: list[str] = Field(default_factory=list)
    keyword_locations: Optional[dict] = None  # {keyword: [locations]}
    keyword_score: Optional[int] = None
    semantic_score: Optional[int] = None
    final_score: Optional[int] = None


class ExtractJdRequest(BaseModel):
    jd_text: str


class ExtractJdResponse(BaseModel):
    extraction_id: str
    extracted_jd_requirements: ExtractedJDRequirementsSchema
    source_jd_hash: str


class ApplyRecommendationRequest(BaseModel):
    recommendation_index: int = 0
    selected_bullet_id: str


class GenerateRequest(BaseModel):
    jd_text: str
    dynamic_prompt: Optional[str] = None
    company_profile: Optional[str] = None


class GenerateResponse(BaseModel):
    version_id: str
    version_number: int
    extracted_jd_requirements: ExtractedJDRequirementsSchema
    summary: str
    selected_bullets: list[SelectedBulletSchema]
    competencies: list[CompetencyCategorySchema]
    role_display_modes: dict[str, str] = Field(default_factory=dict)
    condensed_lines: dict[str, str] = Field(default_factory=dict)
    relevance_rankings: list[RelevanceRankingSchema] = Field(default_factory=list)
    ats_score: Optional[ATSResultSchema] = None


class ApplicationCreate(BaseModel):
    company_name: str
    role_title: str


class ResumeExcludedPositionSchema(BaseModel):
    """Export-only filter: omit this (company, job_title) from assembled resume."""

    company: str = ""
    job_title: str = ""

    @field_validator("company", "job_title", mode="before")
    @classmethod
    def _strip_whitespace(cls, v: object) -> str:
        if v is None:
            return ""
        return str(v).strip()


class ApplicationUpdate(BaseModel):
    company_name: Optional[str] = None
    role_title: Optional[str] = None
    status: Optional[str] = None
    jd_text: Optional[str] = None
    dynamic_prompt: Optional[str] = None
    is_archived: Optional[bool] = None
    sort_order: Optional[int] = None
    include_early_careers: Optional[bool] = None
    resume_excluded_positions: Optional[list[ResumeExcludedPositionSchema]] = None
    use_baseline_comparison: Optional[bool] = None
    selected_resume_source: Optional[str] = None


class ApplicationReorderRequest(BaseModel):
    status: str  # Preparing | Applied | Interview | Rejected
    application_ids: list[str]


class ApplicationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    application_id: str
    company_name: str
    role_title: str
    status: str
    is_archived: bool = False
    include_early_careers: bool = True
    resume_excluded_positions: list[ResumeExcludedPositionSchema] = Field(default_factory=list)
    jd_text: Optional[str] = None
    dynamic_prompt: Optional[str] = None
    company_profile: Optional[str] = None
    latest_hr_score: Optional[float] = None
    latest_ats_score: Optional[float] = None
    sort_order: int = 0
    latest_version_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    status_updated_at: Optional[datetime] = None  # When status last changed (for "when applied")
    still_active: Optional[bool] = None  # True if updated within 14 days
    use_baseline_comparison: bool = False
    baseline_hr_report: Optional[dict] = None
    baseline_comparison_snapshot: Optional[dict] = None
    selected_resume_source: Optional[str] = None

    @field_validator("resume_excluded_positions", mode="before")
    @classmethod
    def _resume_excluded_positions_none(cls, v: object) -> object:
        if v is None:
            return []
        return v


# Manual save: snapshot of current editor state
class SelectedBulletSaveItem(BaseModel):
    source_bullet_id: str
    role_company: str
    role_title: str
    role_city: Optional[str] = None
    role_country: Optional[str] = None
    role_product: Optional[str] = None
    date_range: Optional[str] = None
    original_text: str
    rewritten_text: str
    display_mode: str = "expanded"
    relevance_score: Optional[int] = None
    sort_order: int = 0
    preserved: Optional[bool] = None

    @field_validator("relevance_score", mode="before")
    @classmethod
    def _coerce_relevance_score_save(cls, v: object) -> Optional[int]:
        if v is None:
            return None
        return int(round(float(v)))


class VersionSaveRequest(BaseModel):
    summary_text: str = ""
    selected_bullets: list[SelectedBulletSaveItem] = Field(default_factory=list)
    competencies: list[CompetencyCategorySchema] = Field(default_factory=list)
    role_display_modes: dict[str, str] = Field(default_factory=dict)
    condensed_lines: dict[str, str] = Field(default_factory=dict)


class VersionSummarySchema(BaseModel):
    version_id: str
    version_number: int
    trigger: str
    created_at: datetime
    ats_score: Optional[float] = None
    export_doc_url: Optional[str] = None


class VersionDetailSchema(BaseModel):
    version_id: str
    version_number: int
    trigger: str
    summary_text: Optional[str] = None
    competencies: list = Field(default_factory=list)
    role_display_modes: dict = Field(default_factory=dict)
    condensed_lines: dict = Field(default_factory=dict)
    selected_bullets: list[SelectedBulletSchema] = Field(default_factory=list)
    relevance_rankings: list[RelevanceRankingSchema] = Field(default_factory=list)
    ats_score: Optional[float] = None
    created_at: datetime
    export_doc_url: Optional[str] = None
    checker_results: Optional[dict] = None
    hr_report: Optional[dict] = None


class VersionCompareItem(BaseModel):
    slot_index: int
    role_company: str
    role_title: str
    version_a_source_bullet_id: Optional[str] = None
    version_a_rewritten_text: Optional[str] = None
    version_b_source_bullet_id: Optional[str] = None
    version_b_rewritten_text: Optional[str] = None
    differs: bool


class VersionCompareResponse(BaseModel):
    version_a_id: str
    version_b_id: str
    summary_differs: bool
    version_a_summary: Optional[str] = None
    version_b_summary: Optional[str] = None
    bullet_diffs: list[VersionCompareItem] = Field(default_factory=list)
