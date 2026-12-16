"""Backend checks: free brain first, calls and subscription stay off."""
import importlib
import os

import httpx
import pytest
from fastapi.testclient import TestClient


def load(env: dict):
    for k in [
        "HOLYBIBLE_AI_PROVIDER", "HOLYBIBLE_BRAIN_URL", "ANTHROPIC_API_KEY",
        "HOLYBIBLE_VOICE_CALLS", "LIVEKIT_URL", "LIVEKIT_API_KEY", "LIVEKIT_API_SECRET",
    ]:
        os.environ.pop(k, None)
    os.environ.update(env)
    import app as mod
    return importlib.reload(mod)


BODY = {"mode": "explain", "reference": "John 1", "passage": "In the beginning was the Word."}


def test_default_is_free_and_resting_without_a_brain():
    mod = load({"ANTHROPIC_API_KEY": "should-not-be-used"})
    c = TestClient(mod.app)
    h = c.get("/api/health").json()
    assert h["provider"] == "free"
    assert h["guide_configured"] is False
    assert h["subscription_enabled"] is False
    r = c.post("/api/explain", json=BODY)
    assert r.status_code == 503
    assert "resting" in r.json()["detail"]


def test_free_brain_answers(monkeypatch):
    mod = load({"HOLYBIBLE_BRAIN_URL": "http://brain.test/v1"})
    seen = {}

    async def fake_post(self, url, json=None, headers=None):
        seen["url"] = url
        seen["model"] = json["model"]
        return httpx.Response(200, json={"choices": [{"message": {"content": "A reflection."}}]})

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)
    r = TestClient(mod.app).post("/api/explain", json=BODY)
    assert r.status_code == 200
    assert r.json()["answer"] == "A reflection."
    assert seen["url"] == "http://brain.test/v1/chat/completions"
    assert "anthropic" not in seen["url"]


def test_voice_calls_stay_off_until_switched_on():
    mod = load({"LIVEKIT_URL": "wss://x", "LIVEKIT_API_KEY": "k", "LIVEKIT_API_SECRET": "s"})
    assert TestClient(mod.app).get("/api/health").json()["voice_configured"] is False
    mod = load({"HOLYBIBLE_VOICE_CALLS": "on", "LIVEKIT_URL": "wss://x",
                "LIVEKIT_API_KEY": "k", "LIVEKIT_API_SECRET": "s"})
    assert TestClient(mod.app).get("/api/health").json()["voice_configured"] is True
