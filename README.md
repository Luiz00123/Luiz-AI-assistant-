# Luiz AI 🧸

> Smart friendly AI assistant built with Python & Flask — a funny Swahili-English chatbot
> with streaming replies, conversation memory and switchable personalities.

![Python](https://img.shields.io/badge/Python-3.8%2B-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.x-000000?logo=flask&logoColor=white)
![OpenAI](https://img.shields.io/badge/OpenAI-gpt--4o--mini-412991?logo=openai&logoColor=white)
![Tests](https://img.shields.io/badge/tests-23%20passing-brightgreen)
![License](https://img.shields.io/badge/License-MIT-green)

**Luiz AI** is a chatbot backend powered by the OpenAI API, wrapped in a Flask
server with a modern dark-themed chat UI. It answers with a playful
Swahili-English personality 🧸 — and can switch moods on demand.

## Features

- ⚡ **Streaming replies** — answers appear word-by-word (Server-Sent Events)
- 🧠 **Conversation memory** — per-session history (context-aware follow-ups)
- 🎭 **Switchable personalities** — `friendly 🧸`, `savage 😈`, `professional 🤵`
- 🌍 **Swahili-English persona** — a funny, friendly assistant vibe
- 🖥️ **Web chat UI** — dark theme, typing indicator, mood switcher, saved history
- 📲 **PWA** — installable app on Android/iOS: own icon, standalone window, offline shell
- 🛡️ **Production hardening** — rate limiting, input validation, graceful errors
- 🚀 **Deploy-ready** — `gunicorn` + one-file Render blueprint (`render.yaml`)

## Project Structure

```
Luiz-AI-assistant-/
├── server.py         # Flask app: routes, streaming, memory, rate limiting
├── prompts.py        # Personality engine: identity, moods, house rules
├── index.html        # Web chat UI (dark theme, streaming, mood switcher)
├── render.yaml       # Render deployment blueprint
├── requirements.txt  # flask, gunicorn, openai
├── tests/            # 17 tests (OpenAI mocked)
└── LICENSE           # MIT
```

## Quickstart

**Prerequisites:** Python 3.8+ and an [OpenAI API key](https://platform.openai.com/api-keys).

```bash
git clone https://github.com/Luiz00123/Luiz-AI-assistant-.git
cd Luiz-AI-assistant-

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

pip install -r requirements.txt

export OPENAI_API_KEY="sk-..."   # Windows: set OPENAI_API_KEY=sk-...
python server.py
```

The server starts on **http://localhost:5000** (override with `PORT`).
Open that URL in a browser for the chat UI.

## Personalities

Switch the mood in the UI header, or per request via the `mood` field:

| Mood | Vibe |
|------|------|
| `friendly` *(default)* | Warm, playful, emoji-happy 🧸 |
| `savage` | Playful roasts first, correct answers after 😈 |
| `professional` | Precise, structured, minimal emojis 🤵 |

Set a server-wide default with the `LUIZ_MOOD` environment variable.

## API

### `GET /`

Serves the chat UI.

### `GET /healthz`

Health check — returns status, current model and active session count.

### `GET /config`

Returns the active model, default mood and the list of valid moods.

### `POST /chat`

Send a message, get a complete reply.

**Request**

```bash
curl -X POST http://localhost:5000/chat \
  -H "Content-Type: application/json" \
  -H "X-Session-Id: my-session" \
  -d '{"message": "Habari yako?", "mood": "savage"}'
```

**Response**

```json
{ "reply": "Poa sana! 🧸 Mimi ni Luiz AI...", "session_id": "my-session" }
```

### `POST /chat/stream`

Same as `/chat` but streams the reply as **Server-Sent Events**:

```
data: {"delta": "Poa"}
data: {"delta": " sana! 🧸"}
data: {"session_id": "my-session", "mood": "friendly"}
data: [DONE]
```

### `POST /reset`

Wipe a session's conversation memory: `{"session_id": "my-session"}`.

### Errors

| Status | Meaning |
|--------|---------|
| `400`  | Empty/oversized message or invalid JSON |
| `429`  | Rate limit exceeded (`RATE_LIMIT_PER_MIN`, default 30/min per IP) |
| `502`  | OpenAI request failed — friendly retry message returned |

## Environment Variables

| Variable             | Required | Default        | Description                          |
|----------------------|----------|----------------|--------------------------------------|
| `OPENAI_API_KEY`     | ✅ yes   | —              | API key (OpenAI **au** Z.ai)         |
| `OPENAI_BASE_URL`    | no       | OpenAI default | Base URL ya provider (mf. Z.ai)      |
| `OPENAI_MODEL`       | no       | `gpt-4o-mini`  | Chat model                           |
| `LUIZ_MOOD`          | no       | `friendly`     | Default personality                  |
| `PORT`               | no       | `5000`         | Port the server listens on           |
| `HISTORY_LIMIT`      | no       | `20`           | Messages kept per session            |
| `RATE_LIMIT_PER_MIN` | no       | `30`           | Requests per minute per IP           |
| `MAX_MESSAGE_CHARS`  | no       | `4000`         | Maximum message length               |

## Using Z.ai (or any OpenAI-compatible provider)

Luiz AI's brain is swappable — the OpenAI SDK talks to any OpenAI-compatible API.
To power Luiz AI with **Z.ai** (GLM models), set these environment variables:

| Variable         | Value                            |
|------------------|----------------------------------|
| `OPENAI_API_KEY` | Your Z.ai API key                |
| `OPENAI_BASE_URL`| `https://api.z.ai/api/paas/v4/`  |
| `OPENAI_MODEL`   | `glm-4.7-flash` *(free)*, `glm-4.6`, `glm-5.3-flash`, ... |

No code changes needed — streaming, memory, moods and the UI keep working.
Z.ai's `glm-4.7-flash` and `glm-4.5-flash` models are **free**, so Luiz AI can
run at zero AI cost. Check `/healthz` — it reports the active `provider`.

## Install as an App (PWA)

Luiz AI is a full PWA:

- **Android (Chrome):** open the site → menu ⋮ → **Install app** (or the 📲 button in the 👤 tab)
- **iPhone (Safari):** Share ⬆️ → **Add to Home Screen**

It then runs standalone with its own 🧸 icon, no browser bars, and the static
shell (UI + icons) is cached by a service worker for instant repeat visits.
Chat itself always needs network — it talks to the live AI.

## Deploy to Render

This repo ships with a [Render blueprint](render.yaml):

1. Push the repo to GitHub
2. On [render.com](https://render.com): **New → Blueprint** → pick this repo
3. Add your `OPENAI_API_KEY` when prompted
4. Deploy — health checks hit `/healthz`

Or deploy manually with:

```bash
gunicorn -w 2 --timeout 120 -b 0.0.0.0:$PORT server:app
```

## Tests

```bash
pip install pytest
python -m pytest -v
```

17 tests cover the API, streaming, memory, moods, rate limiting and error
handling — OpenAI is mocked, so no API key or network is needed.

## License

[MIT](LICENSE) © Luiz Vad
