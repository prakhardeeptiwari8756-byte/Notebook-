"""The notebook's database: one SQLite file on your computer.

SQLite is a whole SQL database stored in a single file (backend/notebook.db).
There is no server to install. Python ships with the `sqlite3` module.

Two tables:
  notebooks  one row per notebook ("My notebook", "Physics", ...)
  pages      one row per page; `drawing` holds the tldraw page as JSON text
"""
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from .config import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS notebooks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL,
    color       TEXT    NOT NULL DEFAULT '#2F5BEA',
    created_at  TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS pages (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    notebook_id  INTEGER NOT NULL REFERENCES notebooks(id) ON DELETE CASCADE,
    title        TEXT    NOT NULL,
    drawing      TEXT,               -- tldraw snapshot as JSON, NULL for a blank page
    created_at   TEXT    NOT NULL,
    updated_at   TEXT    NOT NULL
);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def connect():
    """Open the database, hand it to the caller, then save (commit) and close it."""
    conn = sqlite3.connect(settings.database_path)
    conn.row_factory = sqlite3.Row          # rows behave like dicts: row["title"]
    conn.execute("PRAGMA foreign_keys = ON")  # makes ON DELETE CASCADE work
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    """Create the tables if they don't exist, and a first notebook with one page."""
    with connect() as conn:
        conn.executescript(SCHEMA)
        if conn.execute("SELECT COUNT(*) FROM notebooks").fetchone()[0] == 0:
            nb = create_notebook(conn, "My notebook")
            create_page(conn, nb["id"])


# ---------- notebooks ----------

def list_notebooks(conn):
    rows = conn.execute(
        """SELECT n.id, n.name, n.color, n.created_at, COUNT(p.id) AS page_count
           FROM notebooks n LEFT JOIN pages p ON p.notebook_id = n.id
           GROUP BY n.id ORDER BY n.id"""
    ).fetchall()
    return [dict(r) for r in rows]


def get_notebook(conn, notebook_id: int):
    row = conn.execute("SELECT id, name, color, created_at FROM notebooks WHERE id = ?", (notebook_id,)).fetchone()
    return dict(row) if row else None


def create_notebook(conn, name: str, color: str = "#2F5BEA"):
    cur = conn.execute(
        "INSERT INTO notebooks (name, color, created_at) VALUES (?, ?, ?)", (name, color, now())
    )
    return get_notebook(conn, cur.lastrowid)


# ---------- pages ----------

PAGE_SUMMARY = "SELECT id, notebook_id, title, created_at, updated_at FROM pages"


def list_pages(conn, notebook_id: int):
    rows = conn.execute(PAGE_SUMMARY + " WHERE notebook_id = ? ORDER BY id", (notebook_id,)).fetchall()
    return [dict(r) for r in rows]


def get_page(conn, page_id: int):
    """One page, with its drawing turned back from JSON text into a Python dict."""
    row = conn.execute("SELECT * FROM pages WHERE id = ?", (page_id,)).fetchone()
    if not row:
        return None
    page = dict(row)
    page["drawing"] = json.loads(page["drawing"]) if page["drawing"] else None
    return page


def create_page(conn, notebook_id: int, title: str | None = None):
    if title is None:
        count = conn.execute("SELECT COUNT(*) FROM pages WHERE notebook_id = ?", (notebook_id,)).fetchone()[0]
        title = f"Page {count + 1}"
    t = now()
    cur = conn.execute(
        "INSERT INTO pages (notebook_id, title, drawing, created_at, updated_at) VALUES (?, ?, NULL, ?, ?)",
        (notebook_id, title, t, t),
    )
    return get_page(conn, cur.lastrowid)


def update_page(conn, page_id: int, title: str | None = None, drawing: dict | None = None):
    """Change only what was sent: the title, the drawing, or both."""
    if title is not None:
        conn.execute("UPDATE pages SET title = ? WHERE id = ?", (title, page_id))
    if drawing is not None:
        conn.execute("UPDATE pages SET drawing = ? WHERE id = ?", (json.dumps(drawing), page_id))
    conn.execute("UPDATE pages SET updated_at = ? WHERE id = ?", (now(), page_id))
    return get_page(conn, page_id)


def delete_page(conn, page_id: int) -> bool:
    return conn.execute("DELETE FROM pages WHERE id = ?", (page_id,)).rowcount > 0
