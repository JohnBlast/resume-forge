"""API schemas for per-application LLM usage."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class LlmUsageEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    event_id: str
    trigger: str
    trigger_label: str
    provider: str
    model: str
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    cost_usd: float = Field(..., description="USD estimate from list pricing or heuristic")
    cost_basis: str = Field(..., description="api_list_price | estimated")
    created_at: datetime


class LlmUsageSummaryOut(BaseModel):
    application_id: str
    total_calls: int
    total_cost_usd: float
    events: list[LlmUsageEventOut]
    cost_note: str = (
        "Costs multiply API-reported token counts by approximate public list prices per model; "
        "they are not invoice amounts. When token counts are missing, cost uses a character-length heuristic."
    )
