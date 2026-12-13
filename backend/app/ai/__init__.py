"""Picks the AI engine named by the AI_PROVIDER setting.

Today only Gemini is built. "openai", "claude" and "ollama" are reserved names:
add a provider file for each one and a line in `_build` below.
"""
from functools import lru_cache

from ..config import settings
from .base import AIProvider, AIProviderError
from .gemini_provider import GeminiProvider

SUPPORTED = ["gemini"]
PLANNED = ["openai", "claude", "ollama"]


def _build(name: str) -> AIProvider:
    if name == "gemini":
        return GeminiProvider(api_key=settings.gemini_api_key, model=settings.gemini_model)
    if name in PLANNED:
        raise AIProviderError(f"The '{name}' engine is planned but not built yet. Use AI_PROVIDER=gemini for now.")
    raise AIProviderError(f"Unknown AI_PROVIDER '{name}'. Choose one of: {', '.join(SUPPORTED)}.")


@lru_cache
def get_provider() -> AIProvider:
    return _build(settings.ai_provider)


__all__ = ["AIProvider", "AIProviderError", "get_provider", "SUPPORTED", "PLANNED"]
