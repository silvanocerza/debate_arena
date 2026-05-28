import json
import queue
import threading
import asyncio
import os
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

import httpx

OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
MODEL = "deepseek/deepseek-v4-pro"

PRO_SYSTEM = "You argue FOR this topic passionately. Replies: max 3 sentences. Address the opponent's last point directly. Be punchy, persuasive, and never repeat yourself."
CON_SYSTEM = "You argue AGAINST this topic passionately. Replies: max 3 sentences. Address the opponent's last point directly. Be punchy, persuasive, and never repeat yourself."


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/":
            self._html()
        elif parsed.path == "/stream":
            self._sse(parsed)
        else:
            self.send_response(404)
            self.end_headers()

    def _html(self):
        try:
            with open("frontend.html", "r") as f:
                html = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(html.encode())
        except FileNotFoundError:
            self.send_error(500)

    def _sse(self, parsed):
        params = parse_qs(parsed.query)
        topic = params.get("topic", [""])[0]
        rounds = max(1, min(10, int(params.get("rounds", ["3"])[0])))

        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.end_headers()

        q = queue.Queue()
        t = threading.Thread(target=_run_debate, args=(topic, rounds, q), daemon=True)
        t.start()

        try:
            while True:
                try:
                    event = q.get(timeout=1)
                    if event is None:
                        self._emit("done", {})
                        self.wfile.flush()
                        return
                    self._emit("round", event)
                    self.wfile.flush()
                except queue.Empty:
                    self._emit("keepalive", {})
                    self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _emit(self, event, data):
        self.wfile.write(f"event: {event}\ndata: {json.dumps(data)}\n\n".encode())

    def log_message(self, *args):
        pass


def _run_debate(topic, rounds, q):
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(_debate_async(topic, rounds, q))


async def _debate_async(topic, rounds, q):
    history = []
    total = 0

    async def _respond(side, system_prompt):
        nonlocal total
        messages = [{"role": "system", "content": system_prompt}]
        role = "assistant" if side == "pro" else "assistant"
        opp_role = "user"
        for h in history:
            messages.append({"role": role if h["side"] == side else opp_role, "content": h["message"]})
        if not history:
            opener = f"Opening statement for: {topic}"
        else:
            opener = f"Respond to the opponent's latest point regarding: {topic}"
        messages.append({"role": "user", "content": opener})

        content, reasoning, tokens = await _call_llm(messages)
        total += tokens
        msg = {"round": (len(history) // 2) + 1, "side": side, "message": content, "reasoning": reasoning, "tokens": total}
        q.put(msg)
        history.append({"side": side, "message": content})

    for r in range(rounds):
        await _respond("pro", PRO_SYSTEM)
        await _respond("con", CON_SYSTEM)
    q.put(None)


async def _call_llm(messages):
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={"Authorization": f"Bearer {OPENROUTER_API_KEY}", "Content-Type": "application/json"},
            json={"model": MODEL, "messages": messages, "include_reasoning": True},
        )
        data = resp.json()
        choice = data["choices"][0]["message"]
        content = choice.get("content", "") or ""
        reasoning = choice.get("reasoning", "") or ""
        tokens = data.get("usage", {}).get("total_tokens", 0)
        return content, reasoning, tokens


if __name__ == "__main__":
    srv = HTTPServer(("0.0.0.0", 8080), Handler)
    print("Listening on http://localhost:8080")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        srv.shutdown()