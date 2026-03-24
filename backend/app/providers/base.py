"""Base LLM provider interface — common contract for Anthropic and OpenAI."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class LLMProvider(ABC):
    """Common interface for LLM providers. Accepts model, system prompt, user message, temperature — returns structured JSON."""

    @abstractmethod
    async def complete(
        self,
        *,
        model: str,
        system_prompt: str,
        user_message: str,
        temperature: float = 0.0,
        max_tokens: int = 8192,
    ) -> dict[str, Any]:
        """
        Send a completion request and return parsed JSON.

        Returns:
            dict with at least:
            - content: str — the raw response text (may contain JSON)
            - parsed: dict | None — parsed JSON if extraction succeeded
            - citations: list | None — source citations (Anthropic) if available
            - usage: dict | None — token usage if available
        """
        pass
