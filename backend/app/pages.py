"""API routes for notebooks and pages (Day 2).

  GET    /api/notebooks                 list notebooks (with page counts)
  POST   /api/notebooks                 make a new notebook
  GET    /api/notebooks/{id}/pages      list the pages in a notebook (no drawings, so it's fast)
  POST   /api/notebooks/{id}/pages      add a blank page
  GET    /api/pages/{id}                one page, including its drawing
  PUT    /api/pages/{id}                save a page's drawing and/or title
  DELETE /api/pages/{id}                delete a page
"""
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import db

router = APIRouter(prefix="/api")


class NewNotebook(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    color: str = "#2F5BEA"


class NewPage(BaseModel):
    title: str | None = Field(default=None, max_length=120)


class PageUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    drawing: dict[str, Any] | None = None   # the tldraw snapshot, sent as JSON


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
def update_page(page_id: int, body: PageUpdate):
    with db.connect() as conn:
        if not db.get_page(conn, page_id):
            raise HTTPException(status_code=404, detail="Page not found")
        page = db.update_page(conn, page_id, body.title, body.drawing)
    # Send back only the small fields; the frontend already has the drawing.
    return {k: page[k] for k in ("id", "notebook_id", "title", "updated_at")}


@router.delete("/pages/{page_id}", status_code=204)
def delete_page(page_id: int):
    with db.connect() as conn:
        page = db.get_page(conn, page_id)
        if not page:
            raise HTTPException(status_code=404, detail="Page not found")
        if len(db.list_pages(conn, page["notebook_id"])) == 1:
            raise HTTPException(status_code=400, detail="A notebook needs at least one page")
        db.delete_page(conn, page_id)
