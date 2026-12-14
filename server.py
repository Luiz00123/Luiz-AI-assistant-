"""Luiz AI 🧸 — Flask backend with streaming, conversation memory and personas.

Endpoints
---------
GET  /              serve the chat UI (index.html)
GET  /healthz       health check for uptime monitors
POST /chat          one-shot chat: JSON in, JSON out
POST /chat/stream   Server-Sent Events streaming chat
POST /reset         clear a session's conversation memory
"""

from __future__ import annotations

import json
import logging
import os
import re
import time
import uuid
from collections.abc import Iterator

from flask import Flask, Response, jsonify, request, send_from_directory, stream_with_context
from openai import OpenAI

from prompts import DEFAULT_MOOD, VALID_MOODS, get_system_prompt

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("luiz-ai")

app = Flask(__name__, static_folder=None)

MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
BASE_URL = os.getenv("OPENAI_BASE_URL") or os.getenv("ZAI_BASE_URL") or None
HISTORY_LIMIT = int(os.getenv("HISTORY_LIMIT", "20"))
RATE_LIMIT_PER_MIN = int(os.getenv("RATE_LIMIT_PER_MIN", "30"))
MAX_MESSAGE_CHARS = int(os.getenv("MAX_MESSAGE_CHARS", "4000"))

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"), base_url=BASE_URL)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def _provider(base_url: str | None = None) -> str:
    """Human-readable provider name derived from the base URL."""
    url = base_url if base_url is not None else BASE_URL
    if not url:
        return "openai"
    host = url.split("//", 1)[-1].split("/", 1)[0]
    if "z.ai" in host or "zhipu" in host or "bigmodel" in host:
        return "z.ai"
    if "openai" in host:
        return "openai"
    return host


ZAI_DEFAULT_MODEL = "glm-4.7-flash"
OPENAI_MODEL_PATTERN = re.compile(r"^(gpt-|o\d|chatgpt)", re.IGNORECASE)


def _effective_model() -> str:
    """Remap OpenAI-only model names when the provider is Z.ai.

    A very common deploy mistake: switching OPENAI_BASE_URL to Z.ai but
    leaving OPENAI_MODEL as gpt-4o-mini — every request then fails with an
    invalid-model error. Instead of failing, use a working GLM model.
    """
    if _provider() == "z.ai" and OPENAI_MODEL_PATTERN.match(MODEL or ""):
        return ZAI_DEFAULT_MODEL
    return MODEL


def _friendly_error(exc: Exception) -> str:
    """Turn a provider exception into an honest, user-visible message."""
    api_key = os.getenv("OPENAI_API_KEY") or ""
    msg = str(exc) or exc.__class__.__name__
    if api_key:
        msg = msg.replace(api_key, "***")
    return f"Hitilafu kutoka {_provider()}: {msg[:300]}"


def _with_retries(fn, attempts: int = 3):
    """Retry transient provider failures with a short backoff."""
    last_exc: Exception | None = None
    for attempt in range(attempts):
        try:
            return fn()
        except Exception as exc:
            last_exc = exc
            log.warning("provider attempt %d/%d failed: %s", attempt + 1, attempts, exc)
            if attempt < attempts - 1:
                time.sleep(0.5 * (attempt + 1))
    assert last_exc is not None
    raise last_exc

_sessions: dict[str, list[dict]] = {}
_rate: dict[str, list[float]] = {}


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _rate_limited(ip: str) -> bool:
    now = time.time()
    window = [t for t in _rate.get(ip, []) if now - t < 60]
    _rate[ip] = window
    if len(window) >= RATE_LIMIT_PER_MIN:
        return True
    window.append(now)
    return False


def _session_id() -> str:
    return request.headers.get("X-Session-Id") or (request.get_json(silent=True) or {}).get(
        "session_id"
    ) or uuid.uuid4().hex


def _build_messages(session_id: str, text: str) -> list[dict]:
    history = _sessions.setdefault(session_id, [])
    history.append({"role": "user", "content": text})
    trimmed = history[-HISTORY_LIMIT:]
    _sessions[session_id] = trimmed
    return [{"role": "system", "content": get_system_prompt(_mood())}] + trimmed


def _mood() -> str | None:
    return (request.get_json(silent=True) or {}).get("mood") or request.args.get("mood")


def _remember(session_id: str, reply: str) -> None:
    history = _sessions.setdefault(session_id, [])
    history.append({"role": "assistant", "content": reply})
    _sessions[session_id] = history[-HISTORY_LIMIT:]


def _ask(messages: list[dict]) -> str:
    res = _with_retries(
        lambda: client.chat.completions.create(model=_effective_model(), messages=messages)
    )
    return res.choices[0].message.content or ""


def _stream(messages: list[dict]) -> Iterator[str]:
    return _with_retries(
        lambda: client.chat.completions.create(
            model=_effective_model(), messages=messages, stream=True
        )
    )


def _validated_message() -> tuple[str | None, str | None]:
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None, "expected a JSON body: {\"message\": \"...\"}"
    text = str(data.get("message") or "").strip()
    if not text:
        return None, "message must not be empty"
    if len(text) > MAX_MESSAGE_CHARS:
        return None, f"message too long (max {MAX_MESSAGE_CHARS} characters)"
    return text, None


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload)}\n\n"


# ---------------------------------------------------------------------------
# routes
# ---------------------------------------------------------------------------
@app.get("/")
def home():
    return send_from_directory(BASE_DIR, "index.html")


@app.get("/manifest.webmanifest")
def manifest():
    return send_from_directory(
        BASE_DIR, "manifest.webmanifest", mimetype="application/manifest+json"
    )


@app.get("/sw.js")
def service_worker():
    return send_from_directory(
        BASE_DIR, "sw.js", mimetype="text/javascript", max_age=0
    )


@app.get("/icon-192.png")
@app.get("/icon-512.png")
def icon():
    return send_from_directory(BASE_DIR, request.path.lstrip("/"), mimetype="image/png")


@app.get("/healthz")
def healthz():
    return jsonify({
        "status": "ok",
        "model": _effective_model(),
        "configured_model": MODEL,
        "provider": _provider(),
        "sessions": len(_sessions),
    })


@app.post("/chat")
def chat():
    client_ip = request.remote_addr or "unknown"
    if _rate_limited(client_ip):
        return jsonify({"error": "too many requests — slow down 🐢"}), 429
    text, error = _validated_message()
    if error:
        return jsonify({"error": error}), 400
    session_id = _session_id()
    try:
        reply = _ask(_build_messages(session_id, text))
    except Exception as exc:
        log.exception("openai request failed")
        return jsonify({"error": _friendly_error(exc)}), 502
    _remember(session_id, reply)
    return jsonify({"reply": reply, "session_id": session_id})


@app.post("/chat/stream")
def chat_stream():
    client_ip = request.remote_addr or "unknown"
    if _rate_limited(client_ip):
        return jsonify({"error": "too many requests — slow down 🐢"}), 429
    text, error = _validated_message()
    if error:
        return jsonify({"error": error}), 400
    session_id = _session_id()
    mood = _mood()
    messages = _build_messages(session_id, text)

    def generate():
        collected: list[str] = []
        try:
            stream = _stream(messages)
            for chunk in stream:
                delta = chunk.choices[0].delta.content if chunk.choices else None
                if delta:
                    collected.append(delta)
                    yield _sse({"delta": delta})
            _remember(session_id, "".join(collected))
            yield _sse({"session_id": session_id, "mood": mood or DEFAULT_MOOD})
            yield "data: [DONE]\n\n"
        except Exception as exc:
            log.exception("streaming request failed")
            yield _sse({"error": _friendly_error(exc)})
            yield "data: [DONE]\n\n"

    return Response(stream_with_context(generate()), mimetype="text/event-stream")


@app.post("/reset")
def reset():
    data = request.get_json(silent=True) or {}
    session_id = data.get("session_id")
    if not session_id:
        return jsonify({"error": "session_id required"}), 400
    _sessions.pop(str(session_id), None)
    return jsonify({"status": "memory wiped 🧽", "session_id": session_id})


@app.errorhandler(Exception)
def unhandled_error(exc: Exception):
    """Never return an HTML 500 — always JSON, always honest."""
    if isinstance(exc, Exception) and getattr(exc, "code", None) == 404:
        return jsonify({"error": "route haipatikani"}), 404
    log.exception("unhandled error")
    return jsonify({"error": _friendly_error(exc)}), 500


@app.get("/config")
def config():
    return jsonify({
        "model": _effective_model(),
        "configured_model": MODEL,
        "provider": _provider(),
        "default_mood": DEFAULT_MOOD,
        "moods": list(VALID_MOODS),
    })


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
