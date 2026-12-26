#!/usr/bin/env python3
"""`/init` and the global AGENTS.md, inside the real Pi: what reaches the model.

No network, no model, no cost. It cannot judge what a real model writes.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests" / "integration"))
from openrouter_privacy import install_package, pi_command  # noqa: E402

SECTIONS = ("## Project", "## Commands", "## Layout", "## Conventions", "## Do not")
GLOBAL = ROOT / "home" / "private_dot_pi" / "private_agent" / "create_private_AGENTS.md"
REQUESTS: list[list[dict[str, Any]]] = []


class Model(BaseHTTPRequestHandler):
    def log_message(self, *args: object) -> None:
        pass

    def do_POST(self) -> None:
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        REQUESTS.append(body["messages"])
        choice = {"index": 0, "delta": {"content": "done"}, "finish_reason": "stop"}
        chunk = {"id": "x", "object": "chat.completion.chunk", "created": 0, "model": "fake"}
        self.send_response(200)
        self.send_header("content-type", "text/event-stream")
        self.end_headers()
        data = json.dumps({**chunk, "choices": [choice]})
        self.wfile.write(f"data: {data}\n\ndata: [DONE]\n\n".encode())


def ask(env: dict[str, str], work: Path, prompt: str) -> tuple[str, str]:
    """Return what the model received: instructions, then the user message."""
    REQUESTS.clear()
    args = pi_command("--no-session", "--model", "fake/fake", "-p", prompt)
    subprocess.run(
        args, cwd=work, env=env, stdin=subprocess.DEVNULL, capture_output=True, check=True,
        timeout=90,
    )  # fmt: skip
    messages = REQUESTS[0]
    user = json.dumps([m["content"] for m in messages if m["role"] == "user"])
    return json.dumps([m["content"] for m in messages if m["role"] != "user"]), user


def check(base: Path, port: int) -> None:
    agent, work = base / "agent", base / "work"
    agent.mkdir()
    work.mkdir()
    model = {"id": "fake", "contextWindow": 32000, "maxTokens": 2000}
    provider = {"baseUrl": f"http://127.0.0.1:{port}/v1", "api": "openai-completions"}
    providers = {"fake": {**provider, "apiKey": "x", "models": [model]}}
    (agent / "models.json").write_text(json.dumps({"providers": providers}))
    (agent / "AGENTS.md").write_text(GLOBAL.read_text(encoding="utf-8"), encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if not k.startswith("PI_")}
    env.update(HOME=str(base), USERPROFILE=str(base), PI_CODING_AGENT_DIR=str(agent))
    env.update(PI_OFFLINE="1")
    install_package(base, env)

    (work / "CLAUDE.md").write_text("marker-claude-rules\n", encoding="utf-8")
    system, user = ask(env, work, "/init the billing API")
    for section in SECTIONS:
        assert section in user, f"/init did not expand to {section!r}: {user[:300]}"
    assert "the billing API" in user
    assert "Never write secrets" in system, "global AGENTS.md not loaded"
    assert "marker-claude-rules" in system

    # Why /init must not create AGENTS.md next to a CLAUDE.md: it would hide it.
    (work / "AGENTS.md").write_text("marker-agents-rules\n", encoding="utf-8")
    system, _ = ask(env, work, "hello")
    assert "marker-agents-rules" in system
    assert "marker-claude-rules" not in system


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), Model)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            check(Path(tmp).resolve(), server.server_port)
    finally:
        server.shutdown()
    print("init: /init and the global instructions reach the model")


if __name__ == "__main__":
    main()
