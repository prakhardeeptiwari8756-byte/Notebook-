"""Times every AI call and saves the result in the ai_calls table (Day 6).

Every feature calls the AI through `call_ai`, so we get, for free:
  - the time each call took (shown in the app, and averaged on the Review screen)
  - one friendly error format: if the AI fails, the browser gets a 502 with a clear message
"""
import time

from fastapi import HTTPException

from .. import db
from ..ai import AIProviderError


def call_ai(feature: str, fn, *args, **kwargs):
    """Run fn(*args), measure it, log it. Returns (result, milliseconds)."""
    start = time.perf_counter()
    try:
        result = fn(*args, **kwargs)
    except AIProviderError as exc:
        ms = round((time.perf_counter() - start) * 1000)
        db.log_ai_call(feature, ms, ok=False, error=str(exc))
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    ms = round((time.perf_counter() - start) * 1000)
    db.log_ai_call(feature, ms, ok=True)
    return result, ms
