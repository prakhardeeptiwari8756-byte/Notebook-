"""Notebook backend. Start it with:  uvicorn app.main:app --reload

This file is the front door. It creates the FastAPI app, lets the frontend call it
(CORS), creates the database on start, and plugs in one router per feature:

  routes/pages.py       notebooks, pages, autosave, handwriting to text   (Days 2-3)
  routes/search.py      keyword search and the library                    (Day 4)
  routes/planner.py     AI day planner and tasks                          (Day 5)
  routes/stats.py       AI timings, handwriting accuracy, days used        (Day 6)
  routes/ask.py         "Ask your notebook" with RAG                      (V2)
  routes/flashcards.py  auto flashcards with spaced repetition            (V2)
  routes/explain.py     "Explain this" for a circled part                 (V3)
  routes/review.py      evening review and weekly insight                 (V3)
"""
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from . import db
from .ai import PLANNED, SUPPORTED, AIProvider, AIProviderError, get_provider
from .config import settings
from .deps import provider_dep
from .routes import ask, explain, flashcards, pages, planner, review, search, stats
from .services.timing import call_ai


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()   # runs once when the server starts: makes the tables if needed
    yield


app = FastAPI(title="Notebook API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.frontend_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

for module in (pages, search, planner, stats, ask, flashcards, explain, review):
    app.include_router(module.router)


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
    reply, ms = call_ai("hello", provider.generate_text, body.prompt)
    return {"provider": provider.name, "model": provider.model, "reply": reply, "ms": ms}


