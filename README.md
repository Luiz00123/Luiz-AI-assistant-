# Luiz AI 🧸

> Smart friendly AI assistant built with Python & Flask — a funny Swahili-English chatbot.

![Python](https://img.shields.io/badge/Python-3.8%2B-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.x-000000?logo=flask&logoColor=white)
![OpenAI](https://img.shields.io/badge/OpenAI-gpt--3.5--turbo-412991?logo=openai&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)

**Luiz AI** is a lightweight chatbot backend powered by the OpenAI API, wrapped in a tiny
Flask server with a clean dark-themed chat UI. It answers with a playful
Swahili-English personality 🧸.

## Features

- 💬 **Chat API** — simple `POST /chat` endpoint, JSON in, JSON out
- 🌍 **Swahili-English persona** — a funny, friendly assistant vibe
- 🖥️ **Web chat UI** — dark-themed single-page chat interface (`index.html`)
- ⚙️ **Configurable** — port and API key via environment variables
- 🚀 **Deploy-ready** — ships with `gunicorn` for production serving

## Project Structure

```
Luiz-AI-assistant-/
├── server.py         # Flask app: routes + OpenAI integration
├── index.html        # Web chat UI (dark theme)
├── requirements.txt  # Dependencies: flask, gunicorn, openai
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

## API

### `GET /`

Health check — returns a greeting string.

### `POST /chat`

Send a message and get Luiz AI's reply.

**Request**

```bash
curl -X POST http://localhost:5000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Habari yako?"}'
```

**Response**

```json
{ "reply": "Poa sana! 🧸 Mimi ni Luiz AI..." }
```

| Field     | Type   | In       | Description            |
|-----------|--------|----------|------------------------|
| `message` | string | body     | The user's message     |
| `reply`   | string | response | Luiz AI's answer       |

## Web UI

`index.html` is a self-contained chat interface that talks to `POST /chat`.
Open it through any static server, e.g.:

```bash
python -m http.server 8000
# then visit http://localhost:8000
```

> The UI calls `/chat` on the same origin, so serve it behind the same host as
> the Flask API (or adjust the `fetch` URL in `index.html`).

## Environment Variables

| Variable         | Required | Default | Description                  |
|------------------|----------|---------|------------------------------|
| `OPENAI_API_KEY` | ✅ yes   | —       | Your OpenAI API key          |
| `PORT`           | no       | `5000`  | Port the server listens on   |

## Production Deployment

```bash
gunicorn -w 2 -b 0.0.0.0:$PORT server:app
```

Works out of the box on Render, Railway, Fly.io or any platform that detects
Python apps and provides `PORT` + `OPENAI_API_KEY`.

## License

[MIT](LICENSE) © Luiz Vad
