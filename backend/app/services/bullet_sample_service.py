"""Service for generating sample bullet points via LLM (testing helper)."""

from __future__ import annotations

import json
import logging
import re

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.providers.factory import get_provider
from app.services.bullet_bank_service import create_bullet
from app.services.profile_service import get_profile
from app.schemas.bullet_bank import BulletBankEntryCreate

log = logging.getLogger("resumeforge.bullet_sample")

PROMPT = """You are a resume writer. Generate {count} realistic, professional resume bullet points for the following role.

Company: {company}
Job Title: {job_title}
Date Range: {date_range}

Rules:
- Each bullet must start with a strong action verb (Led, Built, Launched, etc.)
- Include specific metrics where plausible (percentages, dollar amounts, team sizes)
- Focus on impact and outcomes, not just responsibilities
- Each bullet should be 1-2 sentences, under 300 characters
- Make them diverse (different projects, skills, achievements)
- Do NOT use placeholder text like [X] or [metric]

Return a JSON array of strings only, e.g. ["Bullet 1...", "Bullet 2..."]
No other text before or after the JSON array."""


def _parse_date_range(date_range: str | None) -> tuple[str | None, str | None]:
    if not date_range or not date_range.strip():
        return None, None
    t = date_range.strip()
    for sep in ["–", "-", "—", " to ", " – "]:
        if sep in t:
            parts = t.split(sep, 2)
            return (parts[0].strip() or None), (parts[1].strip() if len(parts) > 1 else None)
    return t, None


async def generate_and_add_sample_bullets(
    db: AsyncSession,
    company: str,
    job_title: str,
    date_range: str | None,
    count: int = 5,
) -> list[str]:
    """
    Use LLM to generate sample bullet points and add them to the bank.
    Returns list of created bullet IDs (as bullet_text for simplicity in response).
    Gated by allow_sample_generation (dev/demo only; disable in production).
    """
    if not get_settings().allow_sample_generation:
        raise ValueError(
            "Sample bullet generation is disabled. Set ALLOW_SAMPLE_GENERATION=true in .env for development only."
        )
    provider = get_provider()
    settings = get_settings()
    profile = await get_profile(db)
    if not profile:
        raise ValueError("Create a profile first before generating sample bullets.")

    user_msg = PROMPT.format(
        count=count,
        company=company.strip() or "Acme Corp",
        job_title=job_title.strip() or "Product Manager",
        date_range=(date_range or "Present").strip(),
    )
    result = await provider.complete(
        model=settings.generation_model,
        system_prompt="You output only valid JSON. No markdown, no explanation.",
        user_message=user_msg,
        temperature=min(0.7, (settings.generation_temperature or 0.3) + 0.2),
        max_tokens=2048,
    )
    content = (result.get("content") or "").strip()
    parsed = result.get("parsed")
    bullets_text: list[str] = []
    if parsed and isinstance(parsed.get("bullets"), list):
        bullets_text = [str(b) for b in parsed["bullets"] if b][:count]
    elif isinstance(parsed, list):
        bullets_text = [str(b) for b in parsed if b][:count]
    else:
        match = re.search(r"\[[\s\S]*?\]", content)
        if match:
            try:
                arr = json.loads(match.group())
                bullets_text = [str(b) for b in arr if b][:count]
            except json.JSONDecodeError:
                pass
    if not bullets_text:
        log.warning("Could not parse LLM response for sample bullets: %s", content[:200])
        return []

    start, end = _parse_date_range(date_range)
    created = []
    for text in bullets_text:
        if not text or len(text) > 500:
            continue
        bullet = await create_bullet(db, BulletBankEntryCreate(
            company=company.strip(),
            job_title=job_title.strip(),
            date_range_start=start,
            date_range_end=end,
            bullet_text=text.strip(),
            early_career=False,
            import_source="llm_generated",
        ))
        created.append(bullet.bullet_text)
    return created
