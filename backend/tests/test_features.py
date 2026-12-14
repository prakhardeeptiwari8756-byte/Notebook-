"""One test per feature, all with the offline mock AI (see conftest.py)."""
import sqlite3
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import app
from app.services import srs
from app.services.text_tools import chunk_text, similarity

TODAY = date.today()
PNG = b"\x89PNG\r\n\x1a\n fake image bytes"


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def new_page(client, text=None, title=None):
    nb = client.post("/api/notebooks", json={"name": "Physics"}).json()
    page = client.get(f"/api/notebooks/{nb['id']}/pages").json()[0]
    if title:
        client.put(f"/api/pages/{page['id']}", json={"title": title})
    if text is not None:
        client.put(f"/api/pages/{page['id']}", json={"text": text})
    return page["id"], nb["id"]


def test_handwriting_to_text_saves_text_and_times_it(client):
    page_id, _ = new_page(client)
    r = client.post(f"/api/pages/{page_id}/convert", files={"image": ("page.png", PNG, "image/png")})
    assert r.status_code == 200
    body = r.json()
    assert body["text"].startswith("(mock)") and body["ms"] >= 0
    assert client.get(f"/api/pages/{page_id}").json()["text"] == body["text"]


def test_keyword_search_needs_all_words(client):
    new_page(client, "Newton's second law: F = m a. Force equals mass times acceleration.", "Forces")
    new_page(client, "Photosynthesis makes glucose from light.", "Plants")
    hits = client.get("/api/search", params={"q": "mass force"}).json()["results"]
    assert [h["title"] for h in hits] == ["Forces"]
    assert "mass" in hits[0]["snippet"].lower()
    assert client.get("/api/search", params={"q": "mass glucose"}).json()["results"] == []


def test_day_planner_makes_tasks_and_blocks(client):
    r = client.post("/api/plan", json={"day": TODAY.isoformat(), "dump": "Maths homework 1h\nRead chapter 3 30 min",
                                       "start_time": "09:00", "end_time": "18:00"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert [t["title"] for t in body["tasks"]] == ["Maths homework 1h", "Read chapter 3 30 min"]
    blocks = body["plan"]["blocks"]
    assert blocks[0]["start"] == "09:00" and blocks[0]["task_id"] == body["tasks"][0]["id"]
    # tick a task
    t = client.patch(f"/api/tasks/{body['tasks'][0]['id']}", json={"done": True}).json()
    assert t["done"] is True
    assert client.get("/api/plan", params={"day": TODAY.isoformat()}).json()["plan"]["blocks"] == blocks


def test_evening_review_moves_pending_tasks_to_tomorrow(client):
    day = (TODAY + timedelta(days=10)).isoformat()
    a = client.post("/api/tasks", json={"day": day, "title": "Essay"}).json()
    client.post("/api/tasks", json={"day": day, "title": "Lab report"})
    r = client.post("/api/review", json={"day": day, "done_ids": [a["id"]], "note": "tired"}).json()
    assert r["done"] == ["Essay"] and r["moved"] == ["Lab report"] and r["summary"]
    tomorrow = client.get("/api/plan", params={"day": r["moved_to"]}).json()["tasks"]
    assert [(t["title"], t["carried_over"]) for t in tomorrow] == [("Lab report", 1)]


def test_ask_your_notebook_cites_the_right_page(client):
    page_id, _ = new_page(client, "Mitochondria are the powerhouse of the cell. They make ATP energy.", "Cells")
    r = client.post("/api/ask", json={"question": "What do mitochondria make?"}).json()
    assert r["citations"] and r["citations"][0]["page_id"] == page_id
    assert "[1]" in r["answer"]


def test_flashcards_and_spaced_repetition(client):
    page_id, _ = new_page(client, "- Speed is distance over time\n- Velocity has a direction\n- Acceleration is change in velocity")
    cards = client.post(f"/api/pages/{page_id}/flashcards", json={"day": TODAY.isoformat()}).json()["cards"]
    assert len(cards) == 3
    due = client.get("/api/flashcards/due", params={"day": TODAY.isoformat()}).json()
    assert {c["id"] for c in cards} <= {c["id"] for c in due}
    good = client.post(f"/api/flashcards/{cards[0]['id']}/review", json={"grade": "good", "day": TODAY.isoformat()}).json()
    wrong = client.post(f"/api/flashcards/{cards[1]['id']}/review", json={"grade": "again", "day": TODAY.isoformat()}).json()
    assert good["due"] == (TODAY + timedelta(days=1)).isoformat()
    assert wrong["due"] == TODAY.isoformat() and wrong["lapses"] == 1   # wrong ones come back today


def test_flashcards_need_text_first(client):
    page_id, _ = new_page(client)
    r = client.post(f"/api/pages/{page_id}/flashcards", json={"day": TODAY.isoformat()})
    assert r.status_code == 400


def test_srs_intervals_grow():
    card = {"ease": 2.5, "interval_days": 0, "reps": 0, "lapses": 0}
    intervals = []
    for _ in range(4):
        card = srs.schedule(card, "good", TODAY)
        intervals.append(card["interval_days"])
    assert intervals == [1, 3, 8, 20]


def test_explain_this(client):
    page_id, _ = new_page(client, "dy/dx = 2x")
    r = client.post("/api/explain", files={"image": ("part.png", PNG, "image/png")}, data={"page_id": str(page_id)})
    assert r.status_code == 200 and r.json()["explanation"]


def test_study_time_and_weekly_insight(client):
    page_id, nb_id = new_page(client)
    client.put(f"/api/pages/{page_id}", json={"active_seconds": 1800, "day": TODAY.isoformat()})
    client.put(f"/api/pages/{page_id}", json={"active_seconds": 1800, "day": TODAY.isoformat()})
    week_start = TODAY - timedelta(days=TODAY.weekday())
    w = client.get("/api/insights", params={"week_start": week_start.isoformat()}).json()
    assert w["total_hours"] >= 1.0
    review = client.get("/api/review", params={"day": TODAY.isoformat()}).json()
    assert any(p["id"] == page_id for p in review["pages"])
    assert client.post("/api/insights/ai", json={"week_start": week_start.isoformat()}).json()["insight"]


def test_stats_measure_accuracy_and_timing(client):
    page_id, _ = new_page(client)
    client.post(f"/api/pages/{page_id}/convert", files={"image": ("p.png", PNG, "image/png")})
    ai_text = client.get(f"/api/pages/{page_id}").json()["text"]
    client.put(f"/api/pages/{page_id}", json={"text": ai_text})  # checked, no fixes needed
    s = client.get("/api/stats").json()
    assert s["handwriting"]["pages_checked"] >= 1 and s["handwriting"]["accuracy"] == 1.0
    assert any(t["feature"] == "handwriting" for t in s["timing"])


def test_text_helpers():
    assert similarity("hello world", "hello world") == 1.0
    assert 0.8 < similarity("hello world", "helo world") < 1.0
    chunks = chunk_text("line\n" * 400, size=600, overlap=100)
    assert len(chunks) > 1 and all(len(c) <= 600 for c in chunks)


def test_day2_database_is_upgraded(tmp_path, monkeypatch):
    """A notebook.db made on Day 2 gets the new columns and tables, and keeps its pages."""
    path = tmp_path / "day2.db"
    conn = sqlite3.connect(path)
    conn.executescript("""
        CREATE TABLE notebooks (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            color TEXT NOT NULL DEFAULT '#2F5BEA', created_at TEXT NOT NULL);
        CREATE TABLE pages (id INTEGER PRIMARY KEY AUTOINCREMENT, notebook_id INTEGER NOT NULL, title TEXT NOT NULL,
            drawing TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
        INSERT INTO notebooks (name, created_at) VALUES ('Old', 'x');
        INSERT INTO pages (notebook_id, title, created_at, updated_at) VALUES (1, 'Old page', 'x', 'x');
    """)
    conn.commit()
    conn.close()
    monkeypatch.setattr(db.settings, "database_path", str(path))
    db.init_db()
    with db.connect() as conn:
        page = db.get_page(conn, 1)
    assert page["title"] == "Old page" and "text" in page and "text_checked" in page
