"""Auto flashcards with spaced repetition (V2).

  POST   /api/pages/{id}/flashcards       make cards from a page's typed text
  GET    /api/flashcards?notebook_id=     all cards (optionally of one notebook)
  GET    /api/flashcards/due?day=...      cards to study today (wrong ones come back)
  POST   /api/flashcards/{id}/review      {"grade": "again|hard|good|easy", "day": "..."}
  DELETE /api/flashcards/{id}
"""
from datetime import date as Date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, ValidationError

from .. import db
from ..ai import AIProvider
from ..deps import provider_dep
from ..services import srs
from ..services.timing import call_ai

router = APIRouter(prefix="/api")

FLASHCARD_PROMPT = """FEATURE: flashcards
Make {count} flashcards from these handwritten study notes. Each card tests ONE fact or idea
that is actually in the notes. Questions should be short and specific; answers one or two
sentences. Mix "what", "why" and "how" questions. Don't invent facts that aren't in the notes.

<notes>
{notes}
</notes>

Reply with JSON only: {{"cards": [{{"question": "...", "answer": "..."}}]}}"""

CARD_SQL = """SELECT f.*, p.title AS page_title, p.notebook_id, n.name AS notebook
              FROM flashcards f JOIN pages p ON p.id = f.page_id JOIN notebooks n ON n.id = p.notebook_id"""


class Card(BaseModel):
    question: str = Field(min_length=1)
    answer: str = Field(min_length=1)


class MakeCards(BaseModel):
    count: int = Field(default=6, ge=1, le=20)
    day: Date


class Review(BaseModel):
    grade: str = Field(pattern="^(again|hard|good|easy)$")
    day: Date


@router.post("/pages/{page_id}/flashcards", status_code=201)
def make_cards(page_id: int, body: MakeCards, provider: AIProvider = Depends(provider_dep)):
    with db.connect() as conn:
        page = db.get_page(conn, page_id)
    if not page:
        raise HTTPException(status_code=404, detail="Page not found")
    if not (page["text"] or "").strip():
        raise HTTPException(status_code=400, detail="This page has no typed text yet. Press Convert to text first.")
    raw, ms = call_ai("flashcards", provider.generate_json, FLASHCARD_PROMPT.format(count=body.count, notes=page["text"]))
    try:
        cards = [Card.model_validate(c) for c in (raw.get("cards", []) if isinstance(raw, dict) else raw)]
    except (ValidationError, AttributeError) as exc:
        raise HTTPException(status_code=502, detail="The AI's flashcards were not in the right shape. Try again.") from exc
    with db.connect() as conn:
        for c in cards:
            conn.execute(
                "INSERT INTO flashcards (page_id, question, answer, due, created_at) VALUES (?, ?, ?, ?, ?)",
                (page_id, c.question, c.answer, body.day.isoformat(), db.now()),
            )
        rows = conn.execute(CARD_SQL + " WHERE f.page_id = ? ORDER BY f.id DESC LIMIT ?", (page_id, len(cards))).fetchall()
    return {"cards": [dict(r) for r in rows], "ms": ms}


@router.get("/flashcards")
def list_cards(notebook_id: int | None = None):
    with db.connect() as conn:
        if notebook_id:
            rows = conn.execute(CARD_SQL + " WHERE p.notebook_id = ? ORDER BY f.id DESC", (notebook_id,)).fetchall()
        else:
            rows = conn.execute(CARD_SQL + " ORDER BY f.id DESC").fetchall()
    return [dict(r) for r in rows]


@router.get("/flashcards/due")
def due_cards(day: Date, notebook_id: int | None = None):
    sql, params = CARD_SQL + " WHERE f.due <= ?", [day.isoformat()]
    if notebook_id:
        sql, params = sql + " AND p.notebook_id = ?", params + [notebook_id]
    # Cards you got wrong most often first, then the oldest due.
    with db.connect() as conn:
        rows = conn.execute(sql + " ORDER BY f.lapses DESC, f.due, f.id", params).fetchall()
    return [dict(r) for r in rows]


@router.post("/flashcards/{card_id}/review")
def review_card(card_id: int, body: Review):
    with db.connect() as conn:
        row = conn.execute("SELECT * FROM flashcards WHERE id = ?", (card_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Card not found")
        new = srs.schedule(dict(row), body.grade, body.day)
        conn.execute(
            "UPDATE flashcards SET ease = ?, interval_days = ?, reps = ?, lapses = ?, due = ? WHERE id = ?",
            (new["ease"], new["interval_days"], new["reps"], new["lapses"], new["due"], card_id),
        )
    return {"id": card_id, **new}


@router.delete("/flashcards/{card_id}", status_code=204)
def delete_card(card_id: int):
    with db.connect() as conn:
        if conn.execute("DELETE FROM flashcards WHERE id = ?", (card_id,)).rowcount == 0:
            raise HTTPException(status_code=404, detail="Card not found")


