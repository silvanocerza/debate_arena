# AI Debate Arena

Two AI agents debate a topic live. One argues FOR, one argues AGAINST. The conversation streams to a React frontend via Server-Sent Events. You pick the topic and number of rounds from the UI.

**Zero AI frameworks.** Only `httpx` for LLM calls via OpenRouter. No `openai` SDK. No LangChain.

## Quick Start

```bash
docker build -t debate-arena . && docker run -p 8080:8080 -e OPENROUTER_API_KEY=$OPENROUTER_API_KEY debate-arena
```

Then open http://localhost:8080.

## How It Works

- **Backend**: `server.py` — a plain `http.server.HTTPServer` that serves `frontend.html` and a `/stream` SSE endpoint. The debate loop runs in a background thread with its own `asyncio` event loop, pushing events to a `queue.Queue` shared with the SSE handler.
- **Frontend**: `frontend.html` — a single HTML file using React via CDN (no build step). Real-time messages via `EventSource`, dark theme, split-screen layout, collapsible reasoning, and a fun voting section.
- **Model**: `deepseek/deepseek-v4-pro` via [OpenRouter](https://openrouter.ai).
- **Total deps**: 1 (`httpx`). No AI frameworks. ~200 lines of Python.

This is production-grade, containerized, with a real frontend — and it took under 20 minutes with zero AI frameworks.