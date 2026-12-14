"""Day planner and tasks (Day 5).

  POST   /api/plan             make a timed plan for a day from your task dump
  GET    /api/plan?day=...     the saved plan and tasks for a day
  POST   /api/tasks            add one task by hand
  PATCH  /api/tasks/{id}       tick a task done / not done
  DELETE /api/tasks/{id}       remove a task
"""
import json
from datetime import date as Date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .. import db
from ..ai import AIProvider
from ..deps import provider_dep
from ..services import planner
from ..services.timing import call_ai

router = APIRouter(prefix="/api")


class PlanRequest(BaseModel):
    day: Date
    dump: str = Field(min_length=1, max_length=5000)
    start_time: str = "09:00"
    end_time: str = "21:00"
    now: str | None = None   # the browser's local time, "HH:MM"


class NewTask(BaseModel):
    day: Date
    title: str = Field(min_length=1, max_length=200)
    estimate_minutes: int = Field(default=30, ge=5, le=600)


class TaskUpdate(BaseModel):
    done: bool


def tasks_for(conn, day: str):
    rows = conn.execute("SELECT * FROM tasks WHERE day = ? ORDER BY done, id", (day,)).fetchall()
    return [dict(r) | {"done": bool(r["done"])} for r in rows]


@router.post("/plan")
def make_plan(body: PlanRequest, provider: AIProvider = Depends(provider_dep)):
    day = body.day.isoformat()
    with db.connect() as conn:
        carried = [t for t in tasks_for(conn, day) if t["carried_over"] and not t["done"]]
    prompt = planner.build_prompt(body.day, body.now or body.start_time, body.start_time, body.end_time, body.dump, carried)
    raw, ms = call_ai("plan_day", provider.generate_json, prompt)
    plan = planner.parse_plan(raw)

    with db.connect() as conn:
        # Re-planning replaces the tasks the last plan made (not done ones), but keeps carried tasks.
        conn.execute("DELETE FROM tasks WHERE day = ? AND done = 0 AND carried_over = 0", (day,))
        new_ids = []
        for t in plan.tasks:
            cur = conn.execute(
                """INSERT INTO tasks (day, title, estimate_minutes, deadline, priority, created_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (day, t.title, t.estimate_minutes, t.deadline, t.priority, db.now()),
            )
            new_ids.append(cur.lastrowid)
        carried_ids = {t["id"] for t in carried}
        blocks = []
        for b in plan.blocks:
            task_id = None
            if b.task_index is not None and 0 <= b.task_index < len(new_ids):
                task_id = new_ids[b.task_index]
            elif b.carried_id in carried_ids:
                task_id = b.carried_id
            blocks.append({"start": b.start, "end": b.end, "title": b.title,
                           "kind": "break" if b.kind == "break" else "task", "task_id": task_id})
        saved = {"blocks": blocks, "advice": plan.advice, "ms": ms, "start_time": body.start_time, "end_time": body.end_time}
        conn.execute(
            """INSERT INTO plans (day, dump, plan, created_at) VALUES (?, ?, ?, ?)
               ON CONFLICT (day) DO UPDATE SET dump = excluded.dump, plan = excluded.plan, created_at = excluded.created_at""",
            (day, body.dump, json.dumps(saved), db.now()),
        )
        return {"day": day, "dump": body.dump, "plan": saved, "tasks": tasks_for(conn, day)}


@router.get("/plan")
def get_plan(day: Date):
    with db.connect() as conn:
        row = conn.execute("SELECT dump, plan FROM plans WHERE day = ?", (day.isoformat(),)).fetchone()
        return {
            "day": day.isoformat(),
            "dump": row["dump"] if row else "",
            "plan": json.loads(row["plan"]) if row else None,
            "tasks": tasks_for(conn, day.isoformat()),
        }


@router.post("/tasks", status_code=201)
def add_task(body: NewTask):
    with db.connect() as conn:
        cur = conn.execute(
            "INSERT INTO tasks (day, title, estimate_minutes, created_at) VALUES (?, ?, ?, ?)",
            (body.day.isoformat(), body.title, body.estimate_minutes, db.now()),
        )
        row = dict(conn.execute("SELECT * FROM tasks WHERE id = ?", (cur.lastrowid,)).fetchone())
        return row | {"done": bool(row["done"])}


@router.patch("/tasks/{task_id}")
def update_task(task_id: int, body: TaskUpdate):
    with db.connect() as conn:
        if conn.execute("UPDATE tasks SET done = ? WHERE id = ?", (int(body.done), task_id)).rowcount == 0:
            raise HTTPException(status_code=404, detail="Task not found")
        row = dict(conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone())
        return row | {"done": bool(row["done"])}


@router.delete("/tasks/{task_id}", status_code=204)
def delete_task(task_id: int):
    with db.connect() as conn:
        if conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,)).rowcount == 0:
            raise HTTPException(status_code=404, detail="Task not found")
