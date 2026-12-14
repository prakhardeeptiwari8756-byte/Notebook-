"""Evening review and weekly insight (V3).

  GET  /api/review?day=...         today's tasks, pages you wrote on, minutes studied
  POST /api/review                 finish the day: tick tasks, move pending ones to tomorrow, AI summary
  GET  /api/insights?week_start=   hours per subject (notebook), per day, done vs skipped tasks
  POST /api/insights/ai            a short AI comment on the week's numbers
"""
import json
from datetime import date as Date
from datetime import timedelta

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from .. import db
from ..ai import AIProvider
from ..deps import provider_dep
from ..services.timing import call_ai
from .planner import tasks_for

router = APIRouter(prefix="/api")

SUMMARY_PROMPT = """FEATURE: day_summary
Write a short, warm end-of-day summary for a student, in 3 to 5 sentences.
Mention what they finished, what moves to tomorrow, and how long they studied.
End with one concrete suggestion for tomorrow. No headings, no lists.

Date: {day}
Finished: {done}
Moved to tomorrow: {pending}
Pages written today: {pages}
Minutes studied per subject: {minutes}
Their own note about the day: {note}"""

INSIGHT_PROMPT = """FEATURE: weekly_insight
Here are a student's study numbers for one week (JSON). Give 3 short, specific observations
and 1 suggestion for next week, as 4 bullet lines starting with "- ". Be encouraging and honest.
{numbers}"""


class FinishDay(BaseModel):
    day: Date
    done_ids: list[int] = []
    note: str = Field(default="", max_length=2000)


def day_overview(conn, day: str) -> dict:
    pages = conn.execute(
        """SELECT p.id, p.title, n.name AS notebook FROM pages p JOIN notebooks n ON n.id = p.notebook_id
           WHERE p.last_written_day = ?""",
        (day,),
    ).fetchall()
    minutes = conn.execute(
        """SELECT n.name AS notebook, s.seconds FROM study_log s JOIN notebooks n ON n.id = s.notebook_id
           WHERE s.day = ?""",
        (day,),
    ).fetchall()
    review = conn.execute("SELECT note, summary, created_at FROM reviews WHERE day = ?", (day,)).fetchone()
    return {
        "day": day,
        "tasks": tasks_for(conn, day),
        "pages": [dict(p) for p in pages],
        "minutes": {m["notebook"]: round(m["seconds"] / 60) for m in minutes},
        "review": dict(review) if review else None,
    }


@router.get("/review")
def get_review(day: Date):
    with db.connect() as conn:
        return day_overview(conn, day.isoformat())


@router.post("/review")
def finish_day(body: FinishDay, provider: AIProvider = Depends(provider_dep)):
    day, tomorrow = body.day.isoformat(), (body.day + timedelta(days=1)).isoformat()
    with db.connect() as conn:
        tasks = tasks_for(conn, day)
        done, moved = [], []
        for t in tasks:
            if t["id"] in body.done_ids or t["done"]:
                conn.execute("UPDATE tasks SET done = 1 WHERE id = ?", (t["id"],))
                done.append(t["title"])
            elif not t["moved_to"]:
                # Move: the old row remembers where it went (so the week can count it as skipped),
                # and a copy for tomorrow counts one more carry-over.
                conn.execute("UPDATE tasks SET moved_to = ? WHERE id = ?", (tomorrow, t["id"]))
                conn.execute(
                    """INSERT INTO tasks (day, title, estimate_minutes, deadline, priority, carried_over, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (tomorrow, t["title"], t["estimate_minutes"], t["deadline"], t["priority"], t["carried_over"] + 1, db.now()),
                )
                moved.append(t["title"])
        overview = day_overview(conn, day)

    prompt = SUMMARY_PROMPT.format(
        day=day, done=", ".join(done) or "nothing ticked", pending=", ".join(moved) or "nothing",
        pages=", ".join(f"{p['title']} ({p['notebook']})" for p in overview["pages"]) or "none",
        minutes=json.dumps(overview["minutes"]) if overview["minutes"] else "not tracked", note=body.note or "(none)",
    )
    summary, ms = call_ai("day_summary", provider.generate_text, prompt)
    with db.connect() as conn:
        conn.execute(
            """INSERT INTO reviews (day, note, summary, created_at) VALUES (?, ?, ?, ?)
               ON CONFLICT (day) DO UPDATE SET note = excluded.note, summary = excluded.summary, created_at = excluded.created_at""",
            (day, body.note, summary, db.now()),
        )
    return {"day": day, "summary": summary, "done": done, "moved": moved, "moved_to": tomorrow, "ms": ms}


def week_numbers(conn, week_start: Date) -> dict:
    days = [(week_start + timedelta(days=i)).isoformat() for i in range(7)]
    first, last = days[0], days[-1]
    per_notebook = conn.execute(
        """SELECT n.id, n.name, n.color, SUM(s.seconds) AS seconds FROM study_log s
           JOIN notebooks n ON n.id = s.notebook_id WHERE s.day BETWEEN ? AND ?
           GROUP BY n.id ORDER BY seconds DESC""",
        (first, last),
    ).fetchall()
    per_day = dict(conn.execute(
        "SELECT day, SUM(seconds) FROM study_log WHERE day BETWEEN ? AND ? GROUP BY day", (first, last)
    ).fetchall())
    # A task counts once per day it was planned. Done = ticked. Skipped = moved on, or still open on a past day.
    today = Date.today().isoformat()
    task_rows = conn.execute("SELECT * FROM tasks WHERE day BETWEEN ? AND ?", (first, last)).fetchall()
    done = sum(1 for t in task_rows if t["done"])
    skipped = [t for t in task_rows if not t["done"] and (t["moved_to"] or t["day"] < today)]
    most_skipped = conn.execute(
        """SELECT title, MAX(carried_over) AS times FROM tasks WHERE day BETWEEN ? AND ? AND carried_over > 0
           GROUP BY title ORDER BY times DESC LIMIT 5""",
        (first, last),
    ).fetchall()
    return {
        "week_start": first,
        "week_end": last,
        "total_hours": round(sum(r["seconds"] for r in per_notebook) / 3600, 2),
        "per_notebook": [{"notebook": r["name"], "color": r["color"], "hours": round(r["seconds"] / 3600, 2)} for r in per_notebook],
        "per_day": [{"day": d, "hours": round(per_day.get(d, 0) / 3600, 2)} for d in days],
        "tasks_done": done,
        "tasks_skipped": len(skipped),
        "tasks_planned": len(task_rows),
        "most_skipped": [dict(r) for r in most_skipped],
    }


@router.get("/insights")
def insights(week_start: Date):
    with db.connect() as conn:
        return week_numbers(conn, week_start)


class InsightRequest(BaseModel):
    week_start: Date


@router.post("/insights/ai")
def insight_text(body: InsightRequest, provider: AIProvider = Depends(provider_dep)):
    with db.connect() as conn:
        numbers = week_numbers(conn, body.week_start)
    text, ms = call_ai("weekly_insight", provider.generate_text, INSIGHT_PROMPT.format(numbers=json.dumps(numbers)))
    return {"insight": text, "ms": ms}
