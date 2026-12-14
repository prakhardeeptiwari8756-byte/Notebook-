"""A pretend AI engine for trying the app with no API key (AI_PROVIDER=mock).

It does not understand anything. It gives simple, predictable answers so every
screen can be clicked through offline, and so the tests never call the internet.
Each prompt in app/services starts with a line "FEATURE: <name>"; the mock reads
that line to know what kind of answer to fake.
"""
import hashlib
import math
import re

from .base import AIProvider

EMBED_SIZE = 256


def _feature(prompt: str) -> str:
    m = re.match(r"FEATURE: (\w+)", prompt)
    return m.group(1) if m else ""


def _block(prompt: str, name: str) -> str:
    """Text between <name> and </name> in a prompt."""
    m = re.search(rf"<{name}>\n?(.*?)\n?</{name}>", prompt, re.S)
    return m.group(1) if m else ""


class MockProvider(AIProvider):
    name = "mock"

    @property
    def model(self) -> str:
        return "mock (offline demo)"

    def is_configured(self) -> bool:
        return True

    def generate_text(self, prompt: str) -> str:
        feature = _feature(prompt)
        if feature == "ask":
            sources = _block(prompt, "sources")
            first = re.search(r"\[(\d+)\][^\n]*\n(.+)", sources)
            if not first:
                return "I couldn't find that in your notes."
            return f"From your notes: {first.group(2).strip()[:220]} [{first.group(1)}]"
        if feature == "day_summary":
            return "Mock summary: you made progress today. Pending tasks were moved to tomorrow."
        if feature == "weekly_insight":
            return "Mock insight: keep a steady daily rhythm and finish skipped tasks first."
        return "Hello from the mock AI engine. Add a Gemini key to get real answers."

    def generate_json(self, prompt: str):
        feature = _feature(prompt)
        if feature == "plan_day":
            return self._fake_plan(prompt)
        if feature == "flashcards":
            lines = [ln.strip("-• ").strip() for ln in _block(prompt, "notes").splitlines() if len(ln.strip()) > 8]
            return {"cards": [{"question": f"What do your notes say about: {ln[:60]}?", "answer": ln} for ln in lines[:5]]}
        return {}

    def _fake_plan(self, prompt: str):
        dump = _block(prompt, "tasks")
        start = re.search(r"Start time: (\d\d):(\d\d)", prompt)
        minutes = int(start.group(1)) * 60 + int(start.group(2)) if start else 9 * 60
        tasks, blocks = [], []
        for line in [ln.strip("-• ").strip() for ln in dump.splitlines() if ln.strip()]:
            est = 45
            m = re.search(r"(\d+)\s*(min|h)", line)
            if m:
                est = int(m.group(1)) * (60 if m.group(2) == "h" else 1)
            tasks.append({"title": line, "estimate_minutes": est, "deadline": None, "priority": "medium"})
            blocks.append({"start": f"{minutes // 60:02d}:{minutes % 60:02d}", "end": f"{(minutes + est) // 60:02d}:{(minutes + est) % 60:02d}",
                           "title": line, "kind": "task", "task_index": len(tasks) - 1})
            minutes += est
            blocks.append({"start": f"{minutes // 60:02d}:{minutes % 60:02d}", "end": f"{(minutes + 10) // 60:02d}:{(minutes + 10) % 60:02d}",
                           "title": "Short break", "kind": "break", "task_index": None})
            minutes += 10
        return {"tasks": tasks, "blocks": blocks[:-1], "advice": "Mock plan: tasks in the order you wrote them."}

    def read_handwriting(self, image_bytes: bytes, mime_type: str = "image/png") -> str:
        return f"(mock) Handwriting would appear here. The image had {len(image_bytes)} bytes."

    def describe_image(self, image_bytes: bytes, prompt: str, mime_type: str = "image/png") -> str:
        return "(mock) This is where a simple explanation of the circled part would appear."

    def embed(self, texts: list[str]) -> list[list[float]]:
        """A "hashing trick" bag of words: similar words give similar vectors. Good enough offline."""
        out = []
        for text in texts:
            vec = [0.0] * EMBED_SIZE
            for word in re.findall(r"[a-z0-9]+", text.lower()):
                if len(word) > 2:
                    vec[int(hashlib.md5(word.encode()).hexdigest(), 16) % EMBED_SIZE] += 1
            norm = math.sqrt(sum(v * v for v in vec)) or 1.0
            out.append([v / norm for v in vec])
        return out

