"""Checker (hallucination detection) schemas."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class BulletCheckResult(BaseModel):
    selected_bullet_id: str
    status: str  # pass | fail
    reasoning: Optional[str] = None
    flag_reason: Optional[str] = None
    rule_violated: Optional[str] = None


class NLIResult(BaseModel):
    selected_bullet_id: str
    entailment_score: float
    confidence_level: str  # high | low_confidence | likely_drift


class CombinedFlag(BaseModel):
    selected_bullet_id: str
    llm_status: str
    nli_score: Optional[float] = None
    severity: str  # high | medium | low
    action_required: bool


class CheckerResponse(BaseModel):
    llm_results: list[BulletCheckResult] = Field(default_factory=list)
    nli_results: list[NLIResult] = Field(default_factory=list)
    combined_flags: list[CombinedFlag] = Field(default_factory=list)
    summary_results: list[dict] = Field(default_factory=list)
    competency_results: list[dict] = Field(default_factory=list)
    overall_pass: bool
