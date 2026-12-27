#!/usr/bin/env python3
"""The teaching modes, inside the real Pi: what the model is told, turn after turn.

No model, no network and no cost.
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

REQUESTS: list[dict[str, Any]] = []
EXPLAIN = "Teaching mode: explain"
LEARN = "Teaching mode: learn"


class Model(BaseHTTPRequestHandler):
    def log_message(self, *args: object) -> None:
        pass

    def do_POST(self) -> None:
        body = self.rfile.read(int(self.headers["content-length"]))
        REQUESTS.append(json.loads(body))
        base = {"id": "x", "object": "chat.completion.chunk", "created": 0, "model": "fake"}
        delta = {"role": "assistant", "content": "done"}
        choice = {"index": 0, "delta": delta, "finish_reason": "stop"}
        self.send_response(200)
        self.send_header("content-type", "text/event-stream")
        self.end_headers()
        data = json.dumps({**base, "choices": [choice]})
        self.wfile.write(f"data: {data}\n\ndata: [DONE]\n\n".encode())


def session(env: dict[str, str], work: Path, messages: list[str], *args: str) -> None:
    """Send each message over RPC, waiting for the end of each prompt before the next."""
    process = subprocess.Popen(
        [*pi_command("--model", "fake/fake", *args), "--mode", "rpc"],
        cwd=work,
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    )
    assert process.stdin
    assert process.stdout
    watchdog = threading.Timer(90, process.kill)
    watchdog.start()
    try:
        for message in messages:
            process.stdin.write(json.dumps({"type": "prompt", "message": message}) + "\n")
            process.stdin.flush()
            # A command ends with its response, a prompt for the model when the agent settles.
            wanted = "response" if message.startswith("/") else "agent_settled"
            for line in process.stdout:
                if json.loads(line).get("type") == wanted:
                    break
            else:
                raise AssertionError(f"Pi stopped during {message!r}")
    finally:
        watchdog.cancel()
        process.kill()
        process.wait()


def teaching(request: dict[str, Any]) -> str | None:
    """The mode the model is under: the last thing the system messages say about it."""
    mode = None
    for message in request["messages"]:
        if message["role"] not in ("system", "developer"):
            continue
        text = json.dumps(message["content"])
        found = [name for name in (EXPLAIN, LEARN) if name in text]
        if found:
            mode = max(found, key=text.rindex)
        elif "teaching" in text:
            mode = None
    return mode


def check(base: Path, port: int) -> None:
    agent, work = base / "agent", base / "work"
    agent.mkdir()
    work.mkdir()
    model = {"id": "fake", "contextWindow": 32000, "maxTokens": 2000}
    provider = {"baseUrl": f"http://127.0.0.1:{port}/v1", "api": "openai-completions"}
    providers = {"fake": {**provider, "apiKey": "x", "models": [model]}}
    (agent / "models.json").write_text(json.dumps({"providers": providers}))
    env = {k: v for k, v in os.environ.items() if not k.startswith("PI_")}
    env.update(HOME=str(base), USERPROFILE=str(base), PI_CODING_AGENT_DIR=str(agent))
    env.update(PI_OFFLINE="1")
    install_package(base, env)

    session(env, work, ["one", "/explain", "two", "/learn", "three", "/learn", "four", "/learn"])
    seen = [teaching(request) for request in REQUESTS]
    assert seen == [None, EXPLAIN, LEARN, None], seen

    # The last command left learn mode on: a resumed session is still in it.
    REQUESTS.clear()
    session(env, work, ["five"], "--continue")
    assert [teaching(r) for r in REQUESTS] == [LEARN], [teaching(r) for r in REQUESTS]

    # A new session starts without a mode.
    REQUESTS.clear()
    session(env, work, ["six"])
    assert [teaching(r) for r in REQUESTS] == [None]


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), Model)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            check(Path(tmp).resolve(), server.server_port)
    finally:
        server.shutdown()
    print("teach: modes switch, stay in a resumed session and turn off")


if __name__ == "__main__":
    main()
