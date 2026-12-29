#!/usr/bin/env python3
"""The verify extension, inside the real Pi: a broken project, a fake model, real tools.

No model and no cost. The sample project's tools come from uv (cache, or network once).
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

REQUESTS: list[str] = []
SCRIPT: list[tuple[str, dict[str, Any]]] = []

PYPROJECT = """\
[project]
name = "sample"
version = "0"
requires-python = ">=3.12"

[dependency-groups]
dev = ["ruff==0.17.8", "mypy==2.5.0", "pytest==9.2.0"]
"""

# One fault for each tool: an unused import, a wrong type, a failing test.
BROKEN = 'import os\n\n\ndef test_total() -> None:\n    total: int = "1"\n    assert total == 1\n'


class Model(BaseHTTPRequestHandler):
    """Play the scripted tool calls, then keep claiming that the work is done."""

    def log_message(self, *args: object) -> None:
        pass

    def do_POST(self) -> None:
        body = self.rfile.read(int(self.headers["content-length"]))
        REQUESTS.append(body.decode("utf-8"))
        self.reply()

    def reply(self) -> None:
        base = {"id": "x", "object": "chat.completion.chunk", "created": 0, "model": "fake"}
        if SCRIPT:
            name, arguments = SCRIPT.pop(0)
            function = {"name": name, "arguments": json.dumps(arguments)}
            call = {"index": 0, "id": f"c{len(SCRIPT)}", "type": "function", "function": function}
            delta: dict[str, Any] = {"role": "assistant", "tool_calls": [call]}
            reason = "tool_calls"
        else:
            delta, reason = {"role": "assistant", "content": "done"}, "stop"
        choice = {"index": 0, "delta": delta, "finish_reason": reason}
        self.send_response(200)
        self.send_header("content-type", "text/event-stream")
        self.end_headers()
        data = json.dumps({**base, "choices": [choice]})
        self.wfile.write(f"data: {data}\n\ndata: [DONE]\n\n".encode())


def last_message(request: str) -> str:
    return json.dumps(json.loads(request)["messages"][-1])


def check(base: Path, port: int) -> None:
    agent, work = base / "agent", base / "work"
    agent.mkdir()
    work.mkdir()
    (work / "pyproject.toml").write_text(PYPROJECT, encoding="utf-8")
    model = {"id": "fake", "contextWindow": 32000, "maxTokens": 2000}
    provider = {"baseUrl": f"http://127.0.0.1:{port}/v1", "api": "openai-completions"}
    providers = {"fake": {**provider, "apiKey": "x", "models": [model]}}
    (agent / "models.json").write_text(json.dumps({"providers": providers}))

    cache = subprocess.run(
        ["uv", "cache", "dir"], capture_output=True, text=True, check=True
    ).stdout.strip()
    env = {k: v for k, v in os.environ.items() if not k.startswith("PI_")}
    env.pop("VIRTUAL_ENV", None)
    env.update(HOME=str(base), USERPROFILE=str(base), PI_CODING_AGENT_DIR=str(agent))
    env.update(PI_OFFLINE="1", UV_CACHE_DIR=cache)
    install_package(base, env)

    SCRIPT[:] = [("write", {"path": "test_sample.py", "content": BROKEN})]
    run = subprocess.run(
        pi_command("--no-session", "--model", "fake/fake", "--mode", "json", "-p", "go"),
        cwd=work,
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=600,
        check=True,
    )

    # One request for the write, one after it, then one for each of the three retries.
    assert len(REQUESTS) == 5, f"{len(REQUESTS)} requests\n{run.stdout[-3000:]}"
    after_write = last_message(REQUESTS[1])
    assert "F401" not in after_write, f"checked before the end of the run: {after_write}"
    for request in REQUESTS[2:]:
        sent = last_message(request)
        for expected in ("F401", "Incompatible types", "test_total"):
            assert expected in sent, f"{expected} not sent back: {sent}"
    assert "still failing" in run.stdout, run.stdout[-3000:]


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), Model)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            check(Path(tmp).resolve(), server.server_port)
    finally:
        server.shutdown()
    print("verify: errors reached the model and the loop stopped at the limit")


if __name__ == "__main__":
    main()
