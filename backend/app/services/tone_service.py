"""Tone extraction, presets, and adaptation for Q&A Generator."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.providers.factory import get_provider
from app.schemas.qa_generator import ToneProfileSchema
from app.config import get_settings
from app.services.model_config_service import get_effective_config


TONE_PRESET_NAMES = ("concise", "balanced", "detailed", "informal", "formal")


def _load_tone_extractor_prompt() -> str:
    path = Path(__file__).parent.parent / "prompts" / "tone_extractor_v1.txt"
    return path.read_text(encoding="utf-8")


def _load_tone_adapt_prompt() -> str:
    path = Path(__file__).parent.parent / "prompts" / "tone_adapt_v1.txt"
    return path.read_text(encoding="utf-8")


def preset_tone_profile(preset: str) -> ToneProfileSchema:
    """Map preset name to a fixed ToneProfile (Section 3 of implementation plan)."""
    p = (preset or "balanced").lower()
    if p == "concise":
        return ToneProfileSchema(
            source="preset",
            avg_sentence_length=10.0,
            vocabulary_level="simple",
            formality=0.6,
            punctuation_style="minimal dashes, short sentences, periods over commas",
            sample_markers=[
                "gets to the point immediately — no preamble",
                "uses short declarative sentences",
                "avoids adjectives and filler words",
                "one idea per sentence",
                "prefers active voice and strong verbs",
            ],
        )
    if p == "detailed":
        return ToneProfileSchema(
            source="preset",
            avg_sentence_length=25.0,
            vocabulary_level="moderate",
            formality=0.8,
            punctuation_style="structured clauses, occasional semicolons, commas for lists",
            sample_markers=[
                "provides context before making a point",
                "uses connecting phrases to build logical flow",
                "includes specific examples to support claims",
                "comfortable with longer sentences that have multiple clauses",
                "balances technical precision with readability",
            ],
        )
    if p == "informal":
        return ToneProfileSchema(
            source="preset",
            avg_sentence_length=15.0,
            vocabulary_level="simple",
            formality=0.3,
            punctuation_style="contractions throughout, dashes for asides, light punctuation",
            sample_markers=[
                "uses contractions naturally — didn't, I've, we're",
                "writes like talking to a colleague over coffee",
                "uses casual connectors — so, basically, honestly",
                "mixes short punchy sentences with slightly longer ones",
                "comfortable starting sentences with And or But",
                "avoids corporate jargon and buzzwords",
            ],
        )
    if p == "formal":
        return ToneProfileSchema(
            source="preset",
            avg_sentence_length=22.0,
            vocabulary_level="sophisticated",
            formality=0.95,
            punctuation_style="precise, no contractions, semicolons for related clauses",
            sample_markers=[
                "never uses contractions",
                "uses precise vocabulary — 'facilitated' not 'helped'",
                "structures sentences with clear subject-verb-object",
                "avoids colloquialisms and casual language",
                "presents information in logical order with measured tone",
            ],
        )
    # balanced (default)
    return ToneProfileSchema(
        source="preset",
        avg_sentence_length=17.5,
        vocabulary_level="moderate",
        formality=0.7,
        punctuation_style="standard professional, occasional dashes",
        sample_markers=[
            "writes like a competent professional emailing a hiring manager",
            "uses contractions occasionally but not excessively",
            "states things directly without being blunt",
            "mixes concrete specifics with brief context-setting",
            "avoids both corporate buzzwords and overly casual language",
        ],
    )


def _parse_tone_json(parsed: dict | None, raw_content: str) -> ToneProfileSchema | None:
    if parsed and isinstance(parsed, dict):
        try:
            return ToneProfileSchema(
                source="writing_sample",
                avg_sentence_length=float(parsed.get("avg_sentence_length", 15)),
                vocabulary_level=parsed.get("vocabulary_level", "moderate"),
                formality=float(parsed.get("formality", 0.7)),
                punctuation_style=str(parsed.get("punctuation_style", "")),
                sample_markers=list(parsed.get("sample_markers") or []),
            )
        except Exception:
            pass
    # Fallback: crude metrics from text
    text = (raw_content or "").strip()
    if len(text) < 10:
        return None
    sentences = re.split(r"(?<=[.!?])\s+", text)
    sentences = [s for s in sentences if s.strip()]
    words = re.findall(r"\w+", text)
    n = len(sentences) or 1
    avg = len(words) / n if words else 15.0
    return ToneProfileSchema(
        source="writing_sample",
        avg_sentence_length=float(avg),
        vocabulary_level="moderate",
        formality=0.6,
        punctuation_style="extracted from sample (fallback)",
        sample_markers=[],
    )


async def extract_tone_from_writing_sample(
    db: AsyncSession,
    writing_sample: str,
    application_id: str | None = None,
) -> ToneProfileSchema:
    """LLM call to extract ToneProfile from user writing sample. Uses Haiku for cost savings."""
    cfg = await get_effective_config(db, "qa")
    provider = get_provider(cfg["provider"])
    model = get_settings().tone_model
    prompt = _load_tone_extractor_prompt()
    system = "You output JSON only. Follow the output_format exactly.\n" + prompt.split("<input>")[0].strip()
    user_msg = prompt.replace("{writing_sample}", writing_sample)
    res = await provider.complete(
        model=model,
        system_prompt=system[:8000],
        user_message=user_msg,
        temperature=0.1,
        max_tokens=min(1024, cfg["max_tokens"]),
    )
    if application_id:
        from app.services.llm_usage_service import record_llm_call

        await record_llm_call(
            db,
            application_id=application_id,
            trigger="qa_tone_extract",
            provider=str(cfg["provider"]),
            model=str(model),
            result=res,
            system_prompt=system[:8000],
            user_message=user_msg,
        )
    parsed = res.get("parsed")
    if isinstance(parsed, dict):
        prof = _parse_tone_json(parsed, res.get("content") or "")
        if prof:
            return prof
    # Try parse from content
    content = res.get("content") or ""
    from app.providers.anthropic_provider import extract_json_from_text

    j = extract_json_from_text(content)
    if isinstance(j, dict):
        prof = _parse_tone_json(j, content)
        if prof:
            return prof
    return _parse_tone_json(None, writing_sample) or preset_tone_profile("balanced")


async def adapt_answer_tone(
    db: AsyncSession,
    answer_text: str,
    profile: ToneProfileSchema,
    writing_sample: str | None = None,
    application_id: str | None = None,
) -> str:
    """Separate LLM pass: match voice without changing facts."""
    cfg = await get_effective_config(db, "qa")
    provider = get_provider(cfg["provider"])
    template = _load_tone_adapt_prompt()
    tone_json = json.dumps(profile.model_dump(), ensure_ascii=False)
    sample_text = (writing_sample or "").strip()
    if not sample_text:
        sample_text = "(No writing sample provided — use the tone_profile metrics to guide style.)"
    user_msg = (
        template
        .replace("{tone_profile_json}", tone_json)
        .replace("{writing_sample}", sample_text.replace("<", "&lt;").replace(">", "&gt;"))
        .replace("{answer_text}", answer_text.replace("<", "&lt;").replace(">", "&gt;"))
    )
    system = "You are a voice ghostwriter. Output plain text only."
    res = await provider.complete(
        model=cfg["model"],
        system_prompt=system,
        user_message=user_msg,
        temperature=0.3,
        max_tokens=min(4096, cfg["max_tokens"]),
    )
    if application_id:
        from app.services.llm_usage_service import record_llm_call

        await record_llm_call(
            db,
            application_id=application_id,
            trigger="qa_tone_adapt",
            provider=str(cfg["provider"]),
            model=str(cfg["model"]),
            result=res,
            system_prompt=system,
            user_message=user_msg,
        )
    out = (res.get("content") or "").strip()
    if not out:
        return answer_text
    return out


def strip_ai_phrases(text: str) -> str:
    """Light regex cleanup — AI crutch phrases and mechanical transitions.

    Used by Q&A polish pass (regex mode) and tone adapter.
    Only strip phrases no real person would ever write.
    """
    if not text:
        return text
    banned = [
        r"\bI am confident that\s+",
        r"\bAs an experienced professional,?\s*",
        r"\bLeveraging my expertise,?\s*",
        r"\bIn today's fast-paced environment,?\s*",
        r"\bI'd be happy to share\s+",
        r"\bI'm pleased to describe\s+",
        r"\bThis foundation enabled\s+",
        r"\bThis insight led me to\s+",
        r"\bI believe that\s+",
        r"\bI believe\s+",
        r"\bMoving on to[^.]*?[.]\s*",
        r"\bIn terms of[^.]*?[.]\s*",
        r"\bAs for[^.]*?[.]\s*",
        r"\bWith respect to[^.]*?[.]\s*",
    ]
    t = text
    for pat in banned:
        t = re.sub(pat, "", t, flags=re.IGNORECASE)
    # Strip bold/italic markdown that may leak through
    t = re.sub(r"\*\*(.+?)\*\*", r"\1", t)
    t = re.sub(r"\*(.+?)\*", r"\1", t)
    return re.sub(r"\s+", " ", t).strip()
