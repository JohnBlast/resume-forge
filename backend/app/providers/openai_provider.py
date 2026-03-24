"""OpenAI (GPT-4o) LLM provider."""

from __future__ import annotations

import logging
import time
from typing import Any

from openai import AsyncOpenAI

log = logging.getLogger("resumeforge.llm")

from app.config import get_settings
from app.providers.base import LLMProvider
from app.utils.json_extract import parse_json_object_from_text as extract_json_from_text


class OpenAIProvider(LLMProvider):
    """OpenAI GPT-4o provider."""

    def __init__(self, api_key: str | None = None):
        settings = get_settings()
        self._client = AsyncOpenAI(
            api_key=api_key or settings.openai_api_key
        )

    async def complete(
        self,
        *,
        model: str,
        system_prompt: str,
        user_message: str,
        temperature: float = 0.0,
        max_tokens: int = 8192,
    ) -> dict[str, Any]:
        prompt_approx = (len(system_prompt) + len(user_message)) // 4
        log.info(
            "LLM call start | provider=openai | model=%s | temp=%.2f | max_tokens=%d | prompt_approx=%d",
            model, temperature, max_tokens, prompt_approx,
            extra={"provider": "openai", "model": model, "temperature": temperature, "max_tokens": max_tokens, "prompt_approx": prompt_approx},
        )
        start = time.perf_counter()
        try:
            response = await self._client.chat.completions.create(
                model=model,
                max_tokens=max_tokens,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message},
                ],
                temperature=temperature,
            )
            choice = response.choices[0] if response.choices else None
            content = choice.message.content if choice else ""
            parsed = extract_json_from_text(content)
            if parsed is None:
                log.debug(
                    "OpenAI JSON extract returned None | content_length=%d | content_preview=%s",
                    len(content or ""),
                    (content or "")[:500],
                )
            usage = None
            if response.usage:
                usage = {
                    "input_tokens": response.usage.prompt_tokens,
                    "output_tokens": response.usage.completion_tokens,
                }
            duration_ms = (time.perf_counter() - start) * 1000
            inp = response.usage.prompt_tokens if response.usage else 0
            out = response.usage.completion_tokens if response.usage else 0
            log.info(
                "LLM call complete | provider=openai | model=%s | duration_ms=%.0f | input_tokens=%d | output_tokens=%d",
                model, duration_ms, inp, out,
                extra={"provider": "openai", "model": model, "duration_ms": round(duration_ms, 2), "input_tokens": inp, "output_tokens": out, "success": True},
            )
            return {
                "content": content,
                "parsed": parsed,
                "citations": None,
                "usage": usage,
            }
        except Exception as e:
            duration_ms = (time.perf_counter() - start) * 1000
            log.error(
                "LLM call failed | provider=openai | model=%s | duration_ms=%.0f | error=%s",
                model, duration_ms, str(e),
                extra={"provider": "openai", "model": model, "duration_ms": round(duration_ms, 2), "success": False, "error": str(e)},
            )
            raise
