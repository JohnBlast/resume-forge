"""Pydantic schemas for Q&A Generator."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class EvidenceBulletSchema(BaseModel):
    bullet_id: str
    bullet_text: str
    relevance: Literal["direct", "adjacent", "transferable"]


class ToneProfileSchema(BaseModel):
    source: Literal["writing_sample", "preset"]
    avg_sentence_length: float = 15.0
    vocabulary_level: Literal["simple", "moderate", "sophisticated"] = "moderate"
    formality: float = 0.7
    punctuation_style: str = ""
    sample_markers: list[str] = Field(default_factory=list)


class QAGenerateRequest(BaseModel):
    questions: list[str] = Field(..., min_length=1, max_length=10)
    max_words: Optional[int] = Field(None, ge=50, le=800)


class QAQuestionResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    result_id: str
    question_text: str
    question_type: str
    answer_text: str
    answer_strategy: str
    confidence: float
    evidence_bullets: list[EvidenceBulletSchema]
    gap_acknowledged: bool
    warnings: list[str]
    was_edited: bool = False
    was_copied: bool = False


class QAGenerateResponse(BaseModel):
    session_id: str
    tone_profile: ToneProfileSchema
    questions: list[QAQuestionResultResponse]
    generation_metadata: dict


class QAGetResponse(BaseModel):
    session_id: str
    tone_profile: Optional[ToneProfileSchema] = None
    tone_source: str
    tone_preset: Optional[str] = None
    questions: list[QAQuestionResultResponse]


class QAResultPatchRequest(BaseModel):
    answer_text: Optional[str] = None
    was_edited: Optional[bool] = None
    was_copied: Optional[bool] = None


class ExtractToneRequest(BaseModel):
    writing_sample: str = Field(..., min_length=50, max_length=1000)


class ExtractToneResponse(BaseModel):
    tone_profile: ToneProfileSchema
