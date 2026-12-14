"""Tests for the Luiz AI Flask backend (OpenAI is mocked)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

import server


@pytest.fixture
def api():
    server._sessions.clear()
    server._rate.clear()
    server.app.config["TESTING"] = True
    with server.app.test_client() as c:
        yield c


def fake_chunk(text):
    return SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content=text))])


def mock_ask(monkeypatch, reply="Poa! 🧸"):
    calls = []

    def fake_create(model, messages, stream=False):
        calls.append({"model": model, "messages": messages, "stream": stream})
        if stream:
            return iter(fake_chunk(t) for t in reply)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=reply))])

    monkeypatch.setattr(
        server.client.chat.completions, "create", fake_create
    )
    return calls


def test_home_serves_ui(api):
    res = api.get("/")
    assert res.status_code == 200
    assert b"Luiz AI" in res.data
    assert b"chat/stream" in res.data
    assert b"Mwenye Nyumbani" in res.data
    assert b"micBtn" in res.data
    assert b"manifest.webmanifest" in res.data


def test_pwa_assets_served(api):
    manifest_res = api.get("/manifest.webmanifest")
    assert manifest_res.status_code == 200
    assert manifest_res.content_type == "application/manifest+json"
    body = manifest_res.get_json()
    assert body["name"].startswith("Luiz AI")
    assert body["display"] == "standalone"
    assert len(body["icons"]) == 2

    sw_res = api.get("/sw.js")
    assert sw_res.status_code == 200
    assert "text/javascript" in sw_res.content_type
    assert b"luiz-ai-v1" in sw_res.data

    for size in ("192", "512"):
        icon_res = api.get(f"/icon-{size}.png")
        assert icon_res.status_code == 200
        assert icon_res.content_type == "image/png"
        assert icon_res.data[:4] == b"\x89PNG"


def test_healthz(api):
    res = api.get("/healthz")
    assert res.status_code == 200
    assert res.get_json()["status"] == "ok"


def test_config_lists_moods(api):
    res = api.get("/config")
    body = res.get_json()
    assert "friendly" in body["moods"]
    assert "savage" in body["moods"]
    assert "provider" in body


def test_provider_detection():
    assert server._provider(None) == "openai"
    assert server._provider("https://api.openai.com/v1/") == "openai"
    assert server._provider("https://api.z.ai/api/paas/v4/") == "z.ai"
    assert server._provider("https://open.bigmodel.cn/api/paas/v4/") == "z.ai"
    assert server._provider("https://some-proxy.example.com/v1") == "some-proxy.example.com"


def test_chat_requires_json(api):
    res = api.post("/chat")
    assert res.status_code == 400


def test_chat_rejects_empty_message(api):
    res = api.post("/chat", json={"message": "   "})
    assert res.status_code == 400


def test_chat_rejects_oversized_message(api, monkeypatch):
    monkeypatch.setattr(server, "MAX_MESSAGE_CHARS", 10)
    res = api.post("/chat", json={"message": "x" * 50})
    assert res.status_code == 400


def test_chat_returns_reply_and_session(api, monkeypatch):
    mock_ask(monkeypatch, "Karibu! 🧸")
    res = api.post("/chat", json={"message": "Habari?"})
    body = res.get_json()
    assert res.status_code == 200
    assert body["reply"] == "Karibu! 🧸"
    assert body["session_id"]


def test_chat_sends_system_prompt_and_history(api, monkeypatch):
    calls = _capture_create_calls(monkeypatch)
    api.post("/chat", json={"message": "First"}, headers={"X-Session-Id": "s1"})
    api.post("/chat", json={"message": "Second"}, headers={"X-Session-Id": "s1"})
    api.post("/chat", json={"message": "Third"}, headers={"X-Session-Id": "s1"})
    messages = calls[-1]["messages"]
    assert messages[0]["role"] == "system"
    assert "Luiz AI" in messages[0]["content"]
    assert [m["content"] for m in messages[1:]] == [
        "First", "Poa! 🧸", "Second", "Poa! 🧸", "Third",
    ]


def _capture_create_calls(monkeypatch):
    calls = []

    def fake_create(model, messages, stream=False):
        calls.append({"model": model, "messages": messages, "stream": stream})
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="Poa! 🧸"))]
        )

    monkeypatch.setattr(server.client.chat.completions, "create", fake_create)
    return calls


def test_history_capped(api, monkeypatch):
    mock_ask(monkeypatch)
    for i in range(30):
        api.post("/chat", json={"message": f"m{i}"}, headers={"X-Session-Id": "cap"})
    messages = server._sessions["cap"]
    assert len(messages) <= server.HISTORY_LIMIT


def test_mood_changes_system_prompt(api, monkeypatch):
    calls = mock_ask(monkeypatch)
    api.post("/chat", json={"message": "hey", "mood": "savage"})
    assert "SAVAGE" in calls[0]["messages"][0]["content"]


def test_system_prompt_names_the_owner(api, monkeypatch):
    calls = mock_ask(monkeypatch)
    api.post("/chat", json={"message": "who's your owner?"})
    prompt = calls[0]["messages"][0]["content"]
    assert "Luiz Vad" in prompt
    assert "NEVER deny" in prompt


def test_invalid_mood_falls_back(api, monkeypatch):
    calls = mock_ask(monkeypatch)
    api.post("/chat", json={"message": "hey", "mood": "chaotic-evil"})
    assert "SAVAGE" not in calls[0]["messages"][0]["content"]


def test_reset_clears_session(api, monkeypatch):
    mock_ask(monkeypatch)
    api.post("/chat", json={"message": "hi"}, headers={"X-Session-Id": "gone"})
    assert "gone" in server._sessions
    res = api.post("/reset", json={"session_id": "gone"})
    assert res.status_code == 200
    assert "gone" not in server._sessions


def test_reset_requires_session_id(api):
    assert api.post("/reset", json={}).status_code == 400


def test_stream_sse_format(api, monkeypatch):
    def fake_create(model, messages, stream=False):
        assert stream is True
        return iter([fake_chunk("Poa "), fake_chunk("sana 🧸")])

    monkeypatch.setattr(server.client.chat.completions, "create", fake_create)
    res = api.post(
        "/chat/stream", json={"message": "habari?"}, headers={"X-Session-Id": "st"}
    )
    assert res.status_code == 200
    assert res.mimetype == "text/event-stream"
    body = res.data.decode()
    assert body.startswith("data: ")
    assert '"delta"' in body
    assert "[DONE]" in body
    assert server._sessions["st"][-1]["content"] == "Poa sana 🧸"


def test_rate_limit_blocks_after_threshold(api, monkeypatch):
    monkeypatch.setattr(server, "RATE_LIMIT_PER_MIN", 2)
    mock_ask(monkeypatch)
    assert api.post("/chat", json={"message": "1"}).status_code == 200
    assert api.post("/chat", json={"message": "2"}).status_code == 200
    res = api.post("/chat", json={"message": "3"})
    assert res.status_code == 429
    assert "slow down" in res.get_json()["error"]


def test_openai_failure_returns_502(api, monkeypatch):
    def boom(model, messages, stream=False):
        raise RuntimeError("api down")

    monkeypatch.setattr(server.client.chat.completions, "create", boom)
    res = api.post("/chat", json={"message": "hi"})
    assert res.status_code == 502
    error = res.get_json()["error"]
    assert "api down" in error and "Hitilafu kutoka" in error


def test_stream_failure_sends_error_event(api, monkeypatch):
    def boom(model, messages, stream=False):
        raise RuntimeError("api down")

    monkeypatch.setattr(server.client.chat.completions, "create", boom)
    res = api.post("/chat/stream", json={"message": "hi"})
    body = res.data.decode()
    assert "api down" in body
    assert "[DONE]" in body


def test_transient_failure_is_retried(api, monkeypatch):
    calls = {"n": 0}

    def flaky(model, messages, stream=False):
        calls["n"] += 1
        if calls["n"] < 3:
            raise RuntimeError("temporarily overloaded")
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="Sawa! 🧸"))]
        )

    monkeypatch.setattr(server.client.chat.completions, "create", flaky)
    res = api.post("/chat", json={"message": "hi"})
    assert res.status_code == 200
    assert res.get_json()["reply"] == "Sawa! 🧸"
    assert calls["n"] == 3


def test_zai_provider_remaps_openai_model(monkeypatch):
    monkeypatch.setattr(server, "BASE_URL", "https://api.z.ai/api/paas/v4/")
    monkeypatch.setattr(server, "MODEL", "gpt-4o-mini")
    assert server._effective_model() == "glm-4.7-flash"
    monkeypatch.setattr(server, "MODEL", "glm-4.6")
    assert server._effective_model() == "glm-4.6"
    monkeypatch.setattr(server, "BASE_URL", None)
    monkeypatch.setattr(server, "MODEL", "gpt-4o-mini")
    assert server._effective_model() == "gpt-4o-mini"


def test_friendly_error_never_leaks_api_key(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-secret-value")
    exc = RuntimeError("bad key sk-secret-value rejected")
    assert "sk-secret-value" not in server._friendly_error(exc)
    assert "***" in server._friendly_error(exc)
