"""API routes for notebooks and pages (Day 2).

  GET    /api/notebooks                 list notebooks (with page counts)
  POST   /api/notebooks                 make a new notebook
  GET    /api/notebooks/{id}/pages      list the pages in a notebook (no drawings, so it's fast)
  POST   /api/notebooks/{id}/pages      add a blank page
  GET    /api/pages/{id}                one page, including its drawing
  PUT    /api/pages/{id}                save a page's drawing and/or title
  DELETE /api/pages/{id}                delete a page
  POST   /api/pages/{id}/convert        handwriting to text: send the page as an image (Day 3)
"""
import logging
from datetime import date as Date
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from .. import db
from ..ai import AIProvider
from ..deps import optional_provider_dep, provider_dep
from ..services import rag
from ..services.timing import call_ai

log = logging.getLogger(__name__)

router = APIRouter(prefix="/api")


class NewNotebook(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    color: str = "#2F5BEA"


class NewPage(BaseModel):
    title: str | None = Field(default=None, max_length=120)


class PageUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    drawing: dict[str, Any] | None = None   # the tldraw snapshot, sent as JSON
    text: str | None = None                 # typed text, when you correct the AI's reading
    # Writing time since the last save, for the weekly insight. `day` is YOUR local date.
    active_seconds: int = Field(default=0, ge=0, le=3600)
    day: Date | None = None


def reindex(provider: AIProvider | None, page_id: int, text: str) -> None:
    """Update the page in the "Ask your notebook" index. Never blocks saving if it fails."""
    if provider is None:
        return
    try:
        rag.index_page(provider, page_id, text)
    except Exception as exc:  # AI or vector store trouble: log it, keep the save
        log.warning("Could not index page %s for Ask: %s", page_id, exc)


def _notebook_or_404(conn, notebook_id: int):
    nb = db.get_notebook(conn, notebook_id)
    if not nb:
        raise HTTPException(status_code=404, detail="Notebook not found")
    return nb


@router.get("/notebooks")
def list_notebooks():
    with db.connect() as conn:
        return db.list_notebooks(conn)


@router.post("/notebooks", status_code=201)
def create_notebook(body: NewNotebook):
    with db.connect() as conn:
        nb = db.create_notebook(conn, body.name.strip(), body.color)
        db.create_page(conn, nb["id"])   # every notebook starts with one blank page
        return nb


@router.get("/notebooks/{notebook_id}/pages")
def list_pages(notebook_id: int):
    with db.connect() as conn:
        _notebook_or_404(conn, notebook_id)
        return db.list_pages(conn, notebook_id)


@router.post("/notebooks/{notebook_id}/pages", status_code=201)
def create_page(notebook_id: int, body: NewPage | None = None):
    with db.connect() as conn:
        _notebook_or_404(conn, notebook_id)
        return db.create_page(conn, notebook_id, body.title if body else None)


@router.get("/pages/{page_id}")
def get_page(page_id: int):
    with db.connect() as conn:
        page = db.get_page(conn, page_id)
    if not page:
        raise HTTPException(status_code=404, detail="Page not found")
    return page


@router.put("/pages/{page_id}")
def update_page(page_id: int, body: PageUpdate, provider: AIProvider | None = Depends(optional_provider_dep)):
    with db.connect() as conn:
        old = db.get_page(conn, page_id)
        if not old:
            raise HTTPException(status_code=404, detail="Page not found")
        page = db.update_page(conn, page_id, body.title, body.drawing, body.text)
        if body.active_seconds and body.day:
            db.add_study_time(conn, body.day.isoformat(), page["notebook_id"], body.active_seconds, page_id)
    if body.text is not None and body.text != old["text"]:
        reindex(provider, page_id, body.text)
    # Send back only the small fields; the frontend already has the drawing.
    return {k: page[k] for k in ("id", "notebook_id", "title", "text", "updated_at")}


@router.post("/pages/{page_id}/convert")
def convert_page(page_id: int, image: UploadFile = File(...), provider: AIProvider = Depends(provider_dep)):
    """Day 3. The browser draws the page into a PNG and uploads it here.
    We send the PNG to the AI, save the typed text on the page, and index it for Ask."""
    with db.connect() as conn:
        if not db.get_page(conn, page_id):
            raise HTTPException(status_code=404, detail="Page not found")
    # A plain "def" (not "async def"): FastAPI runs it in a side thread, so saving and every
    # other request keep working while we wait for the AI.
    image_bytes = image.file.read()
    if len(image_bytes) > 15 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="The page image is too big (over 15 MB).")
    text, ms = call_ai("handwriting", provider.read_handwriting, image_bytes, image.content_type or "image/png")
    with db.connect() as conn:
        conn.execute(
            "UPDATE pages SET text = ?, ai_text = ?, converted_at = ?, text_checked = 0 WHERE id = ?", (text, text, db.now(), page_id)
        )
    reindex(provider, page_id, text)
    return {"page_id": page_id, "text": text, "ms": ms}


@router.delete("/pages/{page_id}", status_code=204)
def delete_page(page_id: int):
    with db.connect() as conn:
        page = db.get_page(conn, page_id)
        if not page:
            raise HTTPException(status_code=404, detail="Page not found")
        if len(db.list_pages(conn, page["notebook_id"])) == 1:
            raise HTTPException(status_code=400, detail="A notebook needs at least one page")
        db.delete_page(conn, page_id)   # its chunks and flashcards go too (ON DELETE CASCADE)
    rag.get_store().replace_page(page_id, [], [])  # and its vectors
