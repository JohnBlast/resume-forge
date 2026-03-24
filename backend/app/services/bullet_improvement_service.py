"""Bullet improvement service — AI-assisted single-bullet rewrite."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.providers.factory import get_provider
from app.services.llm_usage_service import record_llm_call
from app.services.model_config_service import get_effective_config
from app.services.version_service import get_version


def _load_prompt() -> str:
    path = Path(__file__).parent.parent / "prompts" / "bullet_improvement_v1.txt"
    if path.exists():
        return path.read_text(encoding="utf-8")
    return """<role>
You are a resume bullet improver. Rewrite the given bullet to be stronger while preserving ALL metrics, figures, and entities exactly.
</role>

<rules>
- Preserve every number, percentage, currency, and metric verbatim.
- Preserve every company name, product name, and technology.
- Use action verbs and result-oriented language.
- Keep it concise (one to two sentences).
- Return ONLY the rewritten bullet text, no explanation.
</rules>

<bullet>
{bullet_text}
</bullet>

<optional_instructions>
{instructions}
</optional_instructions>

<output>
Return the improved bullet as plain text. No JSON, no markdown.
</output>"""


async def improve_bullet(
    db: AsyncSession,
    application_id: str,
    version_id: str,
    selected_bullet_id: str,
    instructions: Optional[str] = None,
) -> dict:
    """
    Improve a single bullet using AI. Updates the version's selected bullet.
    Returns { rewritten_text, success }.
    """
    version = await get_version(db, application_id, version_id)
    if not version:
        raise ValueError("Version not found")

    sb = next(
        (b for b in version.selected_bullets if b.selected_bullet_id == selected_bullet_id),
        None,
    )
    if not sb:
        raise ValueError("Selected bullet not found")

    template = _load_prompt()
    prompt = template.replace("{bullet_text}", sb.rewritten_text or sb.original_text)
    prompt = prompt.replace("{instructions}", (instructions or "None. Improve for clarity and impact.").strip())

    cfg = await get_effective_config(db, "bullet_improvement")
    provider = get_provider(cfg.get("provider"))
    result = await provider.complete(
        model=cfg.get("model", "claude-sonnet-4-20250514"),
        system_prompt="You are a resume bullet improver. Return only the rewritten bullet text.",
        user_message=prompt,
        temperature=cfg.get("temperature", 0.3),
        max_tokens=cfg.get("max_tokens", 512),
    )
    await record_llm_call(
        db,
        application_id=application_id,
        trigger="improve_bullet",
        provider=str(cfg.get("provider") or "anthropic"),
        model=str(cfg.get("model", "claude-sonnet-4-20250514")),
        result=result,
        system_prompt="You are a resume bullet improver. Return only the rewritten bullet text.",
        user_message=prompt,
    )
    content = (result.get("content") or "").strip()
    content = re.sub(r"^```\w*\n?", "", content).strip()
    content = re.sub(r"\n?```$", "", content).strip()
    if not content:
        return {"rewritten_text": sb.rewritten_text, "success": False}

    sb.rewritten_text = content
    return {"rewritten_text": content, "success": True}
