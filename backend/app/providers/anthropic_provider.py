"""Anthropic (Claude) LLM provider with optional Citations API support."""

from __future__ import annotations

import logging
import time
from typing import Any

import httpx
from anthropic import AsyncAnthropic

log = logging.getLogger("resumeforge.llm")

from app.config import get_settings
from app.providers.base import LLMProvider
from app.utils.json_extract import parse_json_object_from_text as extract_json_from_text


class AnthropicProvider(LLMProvider):
    """Anthropic Claude provider. Uses streaming to avoid idle-connection drops."""

    def __init__(self, api_key: str | None = None):
        settings = get_settings()
        self._client = AsyncAnthropic(
            api_key=api_key or settings.anthropic_api_key,
            max_retries=0,  # Disable SDK auto-retries to prevent burning credits on connection errors
            timeout=httpx.Timeout(300.0, connect=10.0),  # 5-min read timeout, 10s connect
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
            "LLM call start | provider=anthropic | model=%s | temp=%.2f | max_tokens=%d | prompt_approx=%d",
            model, temperature, max_tokens, prompt_approx,
            extra={"provider": "anthropic", "model": model, "temperature": temperature, "max_tokens": max_tokens, "prompt_approx": prompt_approx},
        )
        start = time.perf_counter()
        try:
            # Use streaming to keep the connection alive and avoid idle-connection
            # timeouts from intermediate proxies / load balancers.  The SDK's
            # stream helper collects everything and gives us a normal Message.
            async with self._client.messages.stream(
                model=model,
                max_tokens=max_tokens,
                system=system_prompt,
                messages=[{"role": "user", "content": user_message}],
                temperature=temperature,
            ) as stream:
                response = await stream.get_final_message()

            content = ""
            citations_list: list[dict] = []
            for block in response.content:
                if block.type == "text":
                    content = block.text
                    if hasattr(block, "citations") and block.citations:
                        citations_list = [c.model_dump() for c in block.citations]
                    break
            parsed = extract_json_from_text(content)
            if parsed is None:
                log.debug(
                    "Anthropic JSON extract returned None | content_length=%d | content_preview=%s",
                    len(content or ""),
                    (content or "")[:500],
                )
            usage = None
            if response.usage:
                usage = {
                    "input_tokens": response.usage.input_tokens,
                    "output_tokens": response.usage.output_tokens,
                }
            duration_ms = (time.perf_counter() - start) * 1000
            inp = response.usage.input_tokens if response.usage else 0
            out = response.usage.output_tokens if response.usage else 0
            log.info(
                "LLM call complete | provider=anthropic | model=%s | duration_ms=%.0f | input_tokens=%d | output_tokens=%d",
                model, duration_ms, inp, out,
                extra={"provider": "anthropic", "model": model, "duration_ms": round(duration_ms, 2), "input_tokens": inp, "output_tokens": out, "success": True},
            )
            return {
                "content": content,
                "parsed": parsed,
                "citations": citations_list if citations_list else None,
                "usage": usage,
            }
        except Exception as e:
            duration_ms = (time.perf_counter() - start) * 1000
            log.error(
                "LLM call failed | provider=anthropic | model=%s | duration_ms=%.0f | error=%s",
                model, duration_ms, str(e),
                extra={"provider": "anthropic", "model": model, "duration_ms": round(duration_ms, 2), "success": False, "error": str(e)},
            )
            raise
