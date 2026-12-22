"""The notebook's database: one SQLite file on your computer.

SQLite is a whole SQL database stored in a single file (backend/notebook.db).
There is no server to install. Python ships with the `sqlite3` module.

Tables (read SCHEMA below for every column):
  notebooks   one row per notebook ("Physics", "Maths"...). A notebook = a subject.
  pages       one row per page: the drawing (tldraw JSON) and its typed text
  tasks       to-dos for a day, made by the day planner
  plans       one timed plan per day (JSON from the AI)
  flashcards  question/answer cards made from a page, with spaced-repetition fields
  chunks      pieces of page text + their vectors, for "Ask your notebook"
  study_log   seconds spent writing, per day and notebook (for weekly insight)
  reviews     the evening review summary for each day
  ai_calls    how long every AI call took (for your resume numbers)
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

CREATE TABLE IF NOT EXISTS tasks (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    day               TEXT    NOT NULL,            -- 'YYYY-MM-DD'
    title             TEXT    NOT NULL,
    estimate_minutes  INTEGER NOT NULL DEFAULT 30,
    deadline          TEXT,
    priority          TEXT    NOT NULL DEFAULT 'medium',
    done              INTEGER NOT NULL DEFAULT 0,  -- SQLite has no true/false: 0 or 1
    carried_over      INTEGER NOT NULL DEFAULT 0,  -- how many times it was moved to the next day
    moved_to          TEXT,                        -- set when the evening review moves it
    created_at        TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS plans (
    day         TEXT PRIMARY KEY,
    dump        TEXT NOT NULL,     -- what you typed in the task box
    plan        TEXT NOT NULL,     -- JSON: {"blocks": [...], "advice": "..."}
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS flashcards (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    page_id        INTEGER NOT NULL REFERENCES pages(id) ON DELETE CASCADE,
    question       TEXT    NOT NULL,
    answer         TEXT    NOT NULL,
    ease           REAL    NOT NULL DEFAULT 2.5,  -- how easy the card is for you (SM-2)
    interval_days  INTEGER NOT NULL DEFAULT 0,    -- days until it shows again
    reps           INTEGER NOT NULL DEFAULT 0,    -- right answers in a row
    lapses         INTEGER NOT NULL DEFAULT 0,    -- times you got it wrong
    due            TEXT    NOT NULL,              -- 'YYYY-MM-DD' when to show it next
    created_at     TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS chunks (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    page_id      INTEGER NOT NULL REFERENCES pages(id) ON DELETE CASCADE,
    chunk_index  INTEGER NOT NULL,
    text         TEXT    NOT NULL,
    embedding    TEXT    NOT NULL      -- JSON list of numbers (only used when ChromaDB is off)
);

CREATE TABLE IF NOT EXISTS study_log (
    day          TEXT    NOT NULL,
    notebook_id  INTEGER NOT NULL REFERENCES notebooks(id) ON DELETE CASCADE,
    seconds      INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (day, notebook_id)
);

CREATE TABLE IF NOT EXISTS reviews (
    day         TEXT PRIMARY KEY,
    note        TEXT,
    summary     TEXT NOT NULL,
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ai_calls (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    feature     TEXT    NOT NULL,   -- 'handwriting', 'plan_day', 'ask'...
    ms          INTEGER NOT NULL,   -- milliseconds the AI took
    ok          INTEGER NOT NULL,   -- 1 worked, 0 failed
    created_at  TEXT    NOT NULL,
    error       TEXT                -- why it failed (empty when it worked)
);
"""

# Columns added after Day 2. A database made earlier doesn't have them yet,
# so init_db adds any that are missing. This is a tiny "migration".
NEW_COLUMNS = {
    "pages": {
        "text": "TEXT",            # typed text (from the AI, maybe corrected by you)
        "ai_text": "TEXT",         # exactly what the AI read, to measure its accuracy
        "converted_at": "TEXT",
        "last_written_day": "TEXT",  # your local date when you last wrote on it
        "text_checked": "INTEGER DEFAULT 0",  # 1 once you've read and fixed the AI's text
    },
    "ai_calls": {"error": "TEXT"},
}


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
        for table, columns in NEW_COLUMNS.items():
            existing = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
            for name, kind in columns.items():
                if name not in existing:
                    conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {kind}")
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

PAGE_SUMMARY = (
    "SELECT id, notebook_id, title, created_at, updated_at, converted_at, "
    "text IS NOT NULL AND text != '' AS has_text FROM pages"
)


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


def update_page(conn, page_id: int, title: str | None = None, drawing: dict | None = None, text: str | None = None):
    """Change only what was sent: the title, the drawing, the typed text, or several."""
    if text is not None:
        conn.execute("UPDATE pages SET text = ?, text_checked = 1 WHERE id = ?", (text, page_id))
    if title is not None:
        conn.execute("UPDATE pages SET title = ? WHERE id = ?", (title, page_id))
    if drawing is not None:
        conn.execute("UPDATE pages SET drawing = ? WHERE id = ?", (json.dumps(drawing), page_id))
    conn.execute("UPDATE pages SET updated_at = ? WHERE id = ?", (now(), page_id))
    return get_page(conn, page_id)


def delete_page(conn, page_id: int) -> bool:
    return conn.execute("DELETE FROM pages WHERE id = ?", (page_id,)).rowcount > 0


def all_pages_with_text(conn):
    """Every page, with its notebook's name, for search and "Ask your notebook"."""
    rows = conn.execute(
        """SELECT p.id, p.title, p.text, p.updated_at, p.notebook_id, n.name AS notebook
           FROM pages p JOIN notebooks n ON n.id = p.notebook_id ORDER BY p.updated_at DESC"""
    ).fetchall()
    return [dict(r) for r in rows]


def add_study_time(conn, day: str, notebook_id: int, seconds: int, page_id: int | None = None) -> None:
    """Add seconds of writing to today's total for this notebook ("upsert")."""
    if page_id:
        conn.execute("UPDATE pages SET last_written_day = ? WHERE id = ?", (day, page_id))
    conn.execute(
        """INSERT INTO study_log (day, notebook_id, seconds) VALUES (?, ?, ?)
           ON CONFLICT (day, notebook_id) DO UPDATE SET seconds = seconds + excluded.seconds""",
        (day, notebook_id, seconds),
    )


def log_ai_call(feature: str, ms: int, ok: bool, error: str | None = None) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT INTO ai_calls (feature, ms, ok, created_at, error) VALUES (?, ?, ?, ?, ?)",
            (feature, ms, int(ok), now(), error[:500] if error else None),
        )
