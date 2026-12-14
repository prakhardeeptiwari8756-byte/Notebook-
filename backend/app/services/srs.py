"""Spaced repetition: decides when each flashcard should come back (V2).

This is a simple version of SM-2, the method used by Anki. The idea:
  - Get a card right -> wait longer before showing it again (1 day, 3 days, then x ease).
  - Get it wrong ("again") -> it comes back today and its ease drops,
    so the ones you get wrong repeat more often.
"""
from datetime import date, timedelta

GRADES = {"again": 0, "hard": 3, "good": 4, "easy": 5}


def schedule(card: dict, grade: str, today: date) -> dict:
    """Return the new ease / interval_days / reps / lapses / due for a card."""
    q = GRADES[grade]
    ease, interval, reps, lapses = card["ease"], card["interval_days"], card["reps"], card["lapses"]

    if q < 3:  # wrong
        reps, interval, lapses = 0, 0, lapses + 1   # 0 days = due again today
    else:
        reps += 1
        if reps == 1:
            interval = 1
        elif reps == 2:
            interval = 3
        else:
            interval = round(interval * ease)
        if grade == "hard":
            interval = max(1, round(interval * 0.6))
        if grade == "easy":
            interval = round(interval * 1.3) + 1

    # SM-2 ease formula: good answers keep it, easy raises it, hard/again lower it.
    ease = max(1.3, ease + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02)))
    return {
        "ease": round(ease, 2),
        "interval_days": interval,
        "reps": reps,
        "lapses": lapses,
        "due": (today + timedelta(days=interval)).isoformat(),
    }
