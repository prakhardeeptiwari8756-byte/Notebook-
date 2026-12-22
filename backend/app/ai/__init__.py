"""Picks the AI engine named by the AI_PROVIDER setting.

  gemini  Google Gemini (default, needs GEMINI_API_KEY)
  mock    a pretend engine that works offline, for trying the app and for tests

"openai", "claude" and "ollama" are reserved names: add a provider file for each
one (copy gemini_provider.py) and a line in `_build` below.
"""
from functools import lru_cache

from ..config import settings
from .base import AIProvider, AIProviderError
from .gemini_provider import GeminiProvider
from .mock_provider import MockProvider

SUPPORTED = ["gemini", "mock"]
PLANNED = ["openai", "claude", "ollama"]


def _build(name: str) -> AIProvider:
    if name == "gemini":
        return GeminiProvider(
            api_key=settings.gemini_api_key,
            model=settings.gemini_model,
            embed_model=settings.gemini_embed_model,
            ipv4_only=settings.gemini_ipv4_only,
            handwriting_thinking=settings.handwriting_thinking,
        )
    if name == "mock":
        return MockProvider()
    if name in PLANNED:
        raise AIProviderError(f"The '{name}' engine is planned but not built yet. Use AI_PROVIDER=gemini for now.")
    raise AIProviderError(f"Unknown AI_PROVIDER '{name}'. Choose one of: {', '.join(SUPPORTED)}.")


@lru_cache
def get_provider() -> AIProvider:
    return _build(settings.ai_provider)


__all__ = ["AIProvider", "AIProviderError", "get_provider", "SUPPORTED", "PLANNED"]
