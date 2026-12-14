"""AI day planner (Day 5): turns a messy task dump into a timed plan.

How it works:
  1. We write a prompt with your task dump, the time window, and any tasks moved
     here from earlier days by the evening review.
  2. The AI replies with JSON (we ask for JSON only, see generate_json).
  3. We check that JSON with Pydantic models below. If the AI sends something
     broken (no times, wrong types), we reject it instead of showing garbage.
"""
import re

from pydantic import BaseModel, Field, ValidationError, field_validator

from ..ai import AIProviderError

PLAN_PROMPT = """FEATURE: plan_day
You plan a student's day. Today is {day} ({weekday}). It is now {now}.
Start time: {start}. End time: {end}.

Here is the student's messy task dump. Each line may include a duration ("1h", "30 min")
or a deadline ("by Friday", "due 5pm"). Guess sensible durations when missing.
<tasks>
{dump}
</tasks>

Tasks moved here from earlier days (they are still pending, plan them early):
<carried>
{carried}
</carried>

Rules:
- Put urgent deadlines and carried-over tasks first. Hard focus work in the morning if possible.
- Add a 5 to 15 minute break after every 60 to 90 minutes of work, and a meal break if the window covers lunch or dinner.
- Never schedule before the start time or after the end time. Blocks must not overlap.
- If everything does not fit, leave the lowest-priority tasks out and say so in "advice".

Reply with JSON only, in exactly this shape:
{{
  "tasks": [{{"title": "...", "estimate_minutes": 45, "deadline": "YYYY-MM-DD or null", "priority": "high|medium|low"}}],
  "blocks": [{{"start": "HH:MM", "end": "HH:MM", "title": "...", "kind": "task|break",
              "task_index": 0, "carried_id": null}}],
  "advice": "one or two short sentences"
}}
"tasks" lists only the NEW tasks from the dump. In "blocks", a task block points at a new task
with "task_index" (its position in "tasks", from 0) or at a carried task with "carried_id".
Break blocks use null for both.
"""

TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


class PlanTask(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    estimate_minutes: int = Field(default=30, ge=5, le=600)
    deadline: str | None = None
    priority: str = "medium"

    @field_validator("priority")
    @classmethod
    def known_priority(cls, v):
        return v if v in ("high", "medium", "low") else "medium"

    @field_validator("deadline")
    @classmethod
    def null_words(cls, v):
        return None if v in (None, "", "null", "none") else v


class PlanBlock(BaseModel):
    start: str
    end: str
    title: str
    kind: str = "task"
    task_index: int | None = None
    carried_id: int | None = None

    @field_validator("start", "end")
    @classmethod
    def hh_mm(cls, v):
        if not TIME.match(v):
            raise ValueError(f"bad time {v!r}")
        return v


class PlanResult(BaseModel):
    tasks: list[PlanTask] = []
    blocks: list[PlanBlock] = []
    advice: str = ""


def build_prompt(day, now: str, start: str, end: str, dump: str, carried: list[dict]) -> str:
    carried_txt = "\n".join(
        f"- carried_id={t['id']}: {t['title']} ({t['estimate_minutes']} min, moved {t['carried_over']}x)" for t in carried
    )
    return PLAN_PROMPT.format(
        day=day.isoformat(), weekday=day.strftime("%A"), now=now, start=start, end=end,
        dump=dump.strip() or "(empty)", carried=carried_txt or "(none)",
    )


def parse_plan(raw) -> PlanResult:
    try:
        plan = PlanResult.model_validate(raw)
    except ValidationError as exc:
        raise AIProviderError(f"The AI's plan was not in the right shape: {exc.errors()[0]['msg']}") from exc
    plan.blocks.sort(key=lambda b: b.start)
    return plan
