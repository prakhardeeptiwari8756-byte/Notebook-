"""Keyword search across all pages (Day 4).

  GET /api/search?q=newton law     pages whose title or typed text contain ALL the words
  GET /api/library                 every page, newest first (the Library screen)

This is plain keyword search: it finds words, not meanings. "Ask your notebook"
(routes/ask.py) is the meaning-based search.
"""
from fastapi import APIRouter

from .. import db
from ..services.text_tools import snippet, words

router = APIRouter(prefix="/api")


def _result(page: dict, query_words: list[str]) -> dict:
    return {
        "id": page["id"],
        "title": page["title"],
        "notebook": page["notebook"],
        "notebook_id": page["notebook_id"],
        "updated_at": page["updated_at"],
        "has_text": bool(page["text"]),
        "snippet": snippet(page["text"] or "", query_words) if page["text"] else "",
    }


@router.get("/search")
def search(q: str = ""):
    query_words = words(q)
    if not query_words:
        return {"query": q, "results": []}
    # Build: WHERE (title LIKE ? OR text LIKE ?) AND (title LIKE ? OR text LIKE ?) ...
    # The ? placeholders keep the user's words out of the SQL itself (safe from SQL injection).
    where = " AND ".join(["(LOWER(p.title) LIKE ? OR LOWER(COALESCE(p.text, '')) LIKE ?)"] * len(query_words))
    params = [f"%{w}%" for w in query_words for _ in range(2)]
    with db.connect() as conn:
        rows = conn.execute(
            f"""SELECT p.id, p.title, p.text, p.updated_at, p.notebook_id, n.name AS notebook
                FROM pages p JOIN notebooks n ON n.id = p.notebook_id
                WHERE {where} ORDER BY p.updated_at DESC LIMIT 50""",
            params,
        ).fetchall()
    results = [_result(dict(r), query_words) for r in rows]
    # Rank: pages that mention the words more often come first.
    results.sort(key=lambda r: -sum(r["snippet"].lower().count(w) + r["title"].lower().count(w) for w in query_words))
    return {"query": q, "results": results}


@router.get("/library")
def library():
    with db.connect() as conn:
        return [_result(p, []) for p in db.all_pages_with_text(conn)]
