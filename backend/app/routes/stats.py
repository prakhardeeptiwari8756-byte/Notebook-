"""Your resume numbers (Day 6).

  GET /api/stats    AI response times per feature, handwriting accuracy, days used

The plan says the project counts for applications once it has real numbers. This route
computes them from your own use, so you can quote them: "handwriting accuracy 94% over
40 pages, median AI response 2.1 s, used daily for 21 days".
"""
from statistics import median

from fastapi import APIRouter

from .. import db
from ..services.text_tools import similarity

router = APIRouter(prefix="/api")


def p95(values: list[int]) -> int:
    values = sorted(values)
    return values[min(len(values) - 1, int(round(0.95 * (len(values) - 1))))]


@router.get("/stats")
def stats():
    with db.connect() as conn:
        calls = conn.execute("SELECT feature, ms, ok FROM ai_calls").fetchall()
        converted = conn.execute(
            "SELECT ai_text, text, text_checked FROM pages WHERE ai_text IS NOT NULL AND ai_text != ''"
        ).fetchall()
        checked = [r for r in converted if r["text_checked"]]
        days_used = conn.execute(
            """SELECT COUNT(*) FROM (
                 SELECT day FROM study_log UNION SELECT day FROM tasks WHERE done = 1 UNION SELECT day FROM reviews)"""
        ).fetchone()[0]
        first_day = conn.execute("SELECT MIN(day) FROM study_log").fetchone()[0]
        totals = {
            "notebooks": conn.execute("SELECT COUNT(*) FROM notebooks").fetchone()[0],
            "pages": conn.execute("SELECT COUNT(*) FROM pages").fetchone()[0],
            "pages_converted": len(converted),
            "flashcards": conn.execute("SELECT COUNT(*) FROM flashcards").fetchone()[0],
            "tasks_done": conn.execute("SELECT COUNT(*) FROM tasks WHERE done = 1").fetchone()[0],
        }

    features = {}
    for c in calls:
        features.setdefault(c["feature"], []).append(c)
    timing = [
        {
            "feature": name,
            "calls": len(rows),
            "success_rate": round(sum(r["ok"] for r in rows) / len(rows), 3),
            "median_ms": round(median(r["ms"] for r in rows if r["ok"]) if any(r["ok"] for r in rows) else 0),
            "p95_ms": p95([r["ms"] for r in rows if r["ok"]]) if any(r["ok"] for r in rows) else 0,
        }
        for name, rows in sorted(features.items())
    ]
    # Accuracy only counts pages you CHECKED (pressed "Save text" after reading it).
    # We compare what the AI read with your corrected text: no changes = 100%.
    accuracy = round(sum(similarity(r["ai_text"], r["text"]) for r in checked) / len(checked), 3) if checked else None
    return {
        "timing": timing,
        "handwriting": {"pages_converted": len(converted), "pages_checked": len(checked), "accuracy": accuracy},
        "days_used": days_used,
        "first_day": first_day,
        "totals": totals,
    }
