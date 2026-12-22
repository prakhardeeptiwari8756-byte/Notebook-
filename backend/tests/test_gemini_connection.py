"""Checks that a shaky connection to Gemini does not fail a task or freeze the backend.

A tiny pretend Gemini server runs on this computer, so no key or internet is needed.
"""
import json
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
import pytest
import uvicorn
from fastapi import HTTPException

from app import db
from app.ai import AIProviderError
from app.ai.gemini_provider import ATTEMPTS, CONNECT_SECONDS, GeminiProvider
from app.ai.mock_provider import MockProvider
from app.deps import provider_dep
from app.main import app
from app.services.timing import call_ai

REPLY = json.dumps({"candidates": [{"content": {"role": "model", "parts": [{"text": "hello"}]}}]}).encode()


@pytest.fixture
def fake_gemini(monkeypatch):
    """Starts the pretend server. Put "drop" or an error code in `plan` to make the next requests fail."""
    plan, calls = [], []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            calls.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            step = plan.pop(0) if plan else 200
            if step == "drop":  # hang up without answering
                self.close_connection = True
                return
            body = REPLY if step == 200 else json.dumps({"error": {"code": step, "message": "no"}}).encode()
            self.send_response(step)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("GOOGLE_GEMINI_BASE_URL", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setattr("app.ai.gemini_provider.RETRY_WAIT_SECONDS", 0)  # don't really wait between tries
    yield plan, calls
    server.shutdown()


def make_provider():
    return GeminiProvider(api_key="test", model="test-model", embed_model="test-embed")


def test_retries_after_dropped_connection_and_overload(fake_gemini):
    plan, calls = fake_gemini
    plan += ["drop", 503]
    assert make_provider().read_handwriting(b"png") == "hello"
    assert len(calls) == 3


def test_gives_a_clear_error_when_every_try_fails(fake_gemini):
    plan, calls = fake_gemini
    plan += ["drop"] * ATTEMPTS
    with pytest.raises(AIProviderError):
        make_provider().generate_text("hi")
    assert len(calls) == ATTEMPTS


def test_does_not_retry_a_problem_that_will_not_go_away(fake_gemini):
    plan, calls = fake_gemini
    plan += [400]
    with pytest.raises(AIProviderError):
        make_provider().generate_text("hi")
    assert len(calls) == 1


def test_connects_over_ipv4_and_gives_up_on_a_silent_address_quickly(fake_gemini, monkeypatch):
    real, seen = socket.create_connection, []

    def spy(address, timeout=None, source_address=None, **kwargs):
        seen.append((timeout, source_address))
        return real(address, timeout, source_address, **kwargs)

    monkeypatch.setattr(socket, "create_connection", spy)
    assert make_provider().generate_text("hi") == "hello"
    assert seen == [(CONNECT_SECONDS, ("0.0.0.0", 0))]


def test_only_handwriting_uses_low_thinking(fake_gemini):
    _, calls = fake_gemini
    make_provider().read_handwriting(b"png")
    make_provider().describe_image(b"png", "Explain this")
    assert calls[0]["generationConfig"]["thinkingConfig"] == {"thinking_level": "LOW"}
    assert "thinkingConfig" not in calls[1].get("generationConfig", {})


def test_the_log_records_why_a_call_failed(tmp_path, monkeypatch):
    monkeypatch.setattr(db.settings, "database_path", str(tmp_path / "old.db"))
    with db.connect() as conn:  # a database made before the "error" column existed
        conn.execute("CREATE TABLE ai_calls (id INTEGER PRIMARY KEY, feature TEXT, ms INTEGER, ok INTEGER, created_at TEXT)")
        conn.execute("INSERT INTO ai_calls VALUES (1, 'handwriting', 5, 1, 'x')")
    db.init_db()

    def fail():
        raise AIProviderError("Server disconnected")

    with pytest.raises(HTTPException):
        call_ai("handwriting", fail)
    with db.connect() as conn:
        assert [r["error"] for r in conn.execute("SELECT error FROM ai_calls ORDER BY id")] == [None, "Server disconnected"]


@pytest.mark.parametrize("path", ["convert", "explain"])
def test_backend_keeps_answering_while_the_ai_is_slow(path):
    started, finish = threading.Event(), threading.Event()

    class SlowProvider(MockProvider):
        def describe_image(self, *args, **kwargs):
            started.set()
            finish.wait(10)
            return "done"

        read_handwriting = describe_image

    app.dependency_overrides[provider_dep] = SlowProvider
    server = uvicorn.Server(uvicorn.Config(app, port=0, log_level="error"))
    threading.Thread(target=server.run, daemon=True).start()
    try:
        while not server.started:
            time.sleep(0.01)
        base = f"http://127.0.0.1:{server.servers[0].sockets[0].getsockname()[1]}"
        page = httpx.get(f"{base}/api/notebooks/1/pages").json()[0]["id"]
        url = f"{base}/api/pages/{page}/convert" if path == "convert" else f"{base}/api/explain"
        replies = []
        job = threading.Thread(target=lambda: replies.append(httpx.post(url, files={"image": b"png"}, timeout=15)))
        job.start()
        assert started.wait(5)
        assert httpx.get(f"{base}/api/health", timeout=2).status_code == 200
        finish.set()
        job.join()
        assert replies[0].status_code == 200
    finally:
        finish.set()
        server.should_exit = True
        app.dependency_overrides.clear()
