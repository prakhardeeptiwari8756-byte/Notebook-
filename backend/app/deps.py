"""Shared "dependencies": small helpers FastAPI runs before a route.

A route that needs the AI writes `provider: AIProvider = Depends(provider_dep)`.
FastAPI calls provider_dep() and passes the result in. Tests swap it for a fake
engine with app.dependency_overrides, so they never call the real AI.
"""
from fastapi import HTTPException

from .ai import AIProvider, AIProviderError, get_provider


def provider_dep() -> AIProvider:
    try:
        return get_provider()
    except AIProviderError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


def optional_provider_dep() -> AIProvider | None:
    """Like provider_dep, but gives None instead of an error. For routes (like saving a page)
    that must keep working even when the AI is not set up."""
    try:
        return get_provider()
    except AIProviderError:
        return None
