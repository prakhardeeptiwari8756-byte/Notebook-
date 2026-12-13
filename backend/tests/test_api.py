from fastapi.testclient import TestClient

from app.ai import AIProvider
from app.main import app, provider_dep


class FakeProvider(AIProvider):
    name = "fake"

    @property
    def model(self):
        return "fake-1"

    def is_configured(self):
        return True

    def generate_text(self, prompt):
        return f"echo: {prompt}"

    def read_handwriting(self, image_bytes, mime_type="image/png"):
        return "typed text"


client = TestClient(app)


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_ai_status_never_leaks_key():
    r = client.get("/api/ai/status")
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"provider", "model", "configured", "error", "supported", "planned"}


def test_ai_hello_uses_provider_interface():
    app.dependency_overrides[provider_dep] = lambda: FakeProvider()
    try:
        r = client.post("/api/ai/hello", json={"prompt": "hi"})
    finally:
        app.dependency_overrides.clear()
    assert r.status_code == 200
    assert r.json() == {"provider": "fake", "model": "fake-1", "reply": "echo: hi"}
