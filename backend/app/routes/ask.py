""""Ask your notebook" (V2). The RAG steps are explained in services/rag.py.

  POST /api/ask            {"question": "..."} -> answer + the pages it came from
  GET  /api/ask/status     how many chunks are indexed, and which vector store is used
  POST /api/ask/reindex    rebuild the index from every page's typed text
"""
import re

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from .. import db
from ..ai import AIProvider
from ..deps import provider_dep
from ..services import rag
from ..services.timing import call_ai

router = APIRouter(prefix="/api/ask")


class Question(BaseModel):
    question: str = Field(min_length=2, max_length=1000)


def answer_question(provider: AIProvider, question: str) -> dict:
    """Shared by the route and by eval/run_eval.py."""
    hits, retrieve_ms = call_ai("ask_retrieve", rag.retrieve, provider, question)
    if not hits:
        return {"answer": "I couldn't find that in your notes. Convert some pages to text first, then ask again.",
                "citations": [], "ms": retrieve_ms}
    answer, answer_ms = call_ai("ask", provider.generate_text, rag.build_prompt(question, hits))
    used = {int(n) for n in re.findall(r"\[(\d+)\]", answer)}
    citations = [
        {"n": i, "page_id": h["page_id"], "title": h["title"], "notebook": h["notebook"],
         "notebook_id": h["notebook_id"], "snippet": h["text"][:240], "score": round(h["score"], 3), "used": i in used}
        for i, h in enumerate(hits, start=1)
    ]
    return {"answer": answer, "citations": citations, "ms": retrieve_ms + answer_ms}


@router.post("")
def ask(body: Question, provider: AIProvider = Depends(provider_dep)):
    return answer_question(provider, body.question)


@router.get("/status")
def status():
    store = rag.get_store()
    with db.connect() as conn:
        pages_with_text = conn.execute("SELECT COUNT(*) FROM pages WHERE text IS NOT NULL AND text != ''").fetchone()[0]
    return {"store": store.name, "chunks": store.count(), "pages_with_text": pages_with_text}


@router.post("/reindex")
def reindex(provider: AIProvider = Depends(provider_dep)):
    with db.connect() as conn:
        pages = [p for p in db.all_pages_with_text(conn) if p["text"]]
    rag.get_store().reset()  # start clean, e.g. after changing GEMINI_EMBED_MODEL
    chunks = 0
    for p in pages:
        n, _ = call_ai("embed", rag.index_page, provider, p["id"], p["text"])
        chunks += n
    return {"pages": len(pages), "chunks": chunks}
