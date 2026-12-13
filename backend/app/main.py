"""Notebook backend. Start it with:  uvicorn app.main:app --reload"""
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .ai import PLANNED, SUPPORTED, AIProvider, AIProviderError, get_provider
from .config import settings

app = FastAPI(title="Notebook API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.frontend_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


def provider_dep() -> AIProvider:
    try:
        return get_provider()
    except AIProviderError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/api/health")
def health():
    """Hello world: proves the backend is running."""
    return {"status": "ok", "app": "Notebook", "message": "Hello from the Notebook backend"}


@app.get("/api/ai/status")
def ai_status():
    """Which AI engine is active and whether its key is set. Never returns the key itself."""
    try:
        provider = get_provider()
    except AIProviderError as exc:
        return {"provider": settings.ai_provider, "model": None, "configured": False, "error": str(exc),
                "supported": SUPPORTED, "planned": PLANNED}
    return {"provider": provider.name, "model": provider.model, "configured": provider.is_configured(),
            "error": None, "supported": SUPPORTED, "planned": PLANNED}


class AskRequest(BaseModel):
    prompt: str = "Say hello to Notebook in one short, friendly sentence."


@app.post("/api/ai/hello")
def ai_hello(body: AskRequest, provider: AIProvider = Depends(provider_dep)):
    """Sends one small prompt to the AI engine to check the API key works."""
    try:
        reply = provider.generate_text(body.prompt)
    except AIProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {"provider": provider.name, "model": provider.model, "reply": reply}
