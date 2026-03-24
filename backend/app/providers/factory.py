"""Provider factory — returns the configured LLM provider."""

from __future__ import annotations

from app.config import get_settings
from app.providers.anthropic_provider import AnthropicProvider
from app.providers.base import LLMProvider
from app.providers.openai_provider import OpenAIProvider


def get_provider(provider_name: str | None = None) -> LLMProvider:
    """Get the configured LLM provider for the given task."""
    settings = get_settings()
    name = provider_name or settings.generation_provider
    if name == "openai":
        return OpenAIProvider()
    return AnthropicProvider()
