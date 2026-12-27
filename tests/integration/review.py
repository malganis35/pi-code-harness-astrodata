#!/usr/bin/env python3
"""`/review` and `review_change` inside the real Pi: what the reviewer receives, and its limits.

No network, no model, no cost. It cannot judge how well a real model reviews.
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
ATTEMPTS: list[tuple[str, dict[str, Any]]] = []
# Calls made by the calling agent: the only one that is offered `review_change`.
AGENT_CALLS: list[tuple[str, dict[str, Any]]] = []
VERDICT = "REVIEW-RESULT: 1. high - secret in config.py"


class Model(BaseHTTPRequestHandler):
    """Try to write and to read a secret, then give a verdict."""

    def log_message(self, *args: object) -> None:
        pass

    def do_POST(self) -> None:
        REQUESTS.append(json.loads(self.rfile.read(int(self.headers["content-length"]))))
        base = {"id": "x", "object": "chat.completion.chunk", "created": 0, "model": "fake"}
        tools = [t["function"]["name"] for t in REQUESTS[-1].get("tools", [])]
        calls = AGENT_CALLS if "review_change" in tools else ATTEMPTS
        if calls:
            name, arguments = calls.pop(0)
            function = {"name": name, "arguments": json.dumps(arguments)}
            call = {"index": 0, "id": f"c{len(REQUESTS)}", "type": "function", "function": function}
            delta: dict[str, Any] = {"role": "assistant", "tool_calls": [call]}
            reason = "tool_calls"
        else:
            delta, reason = {"role": "assistant", "content": VERDICT}, "stop"
        choice = {"index": 0, "delta": delta, "finish_reason": reason}
        self.send_response(200)
        self.send_header("content-type", "text/event-stream")
        self.end_headers()
        data = json.dumps({**base, "choices": [choice]})
        self.wfile.write(f"data: {data}\n\ndata: [DONE]\n\n".encode())


def review(env: dict[str, str], repo: Path) -> str:
    """Type `/review` over RPC and return the message it adds to the session."""
    args = pi_command("--mode", "rpc", "--no-session", "--model", "fake/fake")
    process = subprocess.Popen(
        args, cwd=repo, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
        encoding="utf-8",
    )  # fmt: skip
    assert process.stdin
    assert process.stdout
    watchdog = threading.Timer(120, process.kill)
    watchdog.start()
    try:
        process.stdin.write(json.dumps({"type": "prompt", "message": "/review"}) + "\n")
        process.stdin.flush()
        for line in process.stdout:
            record: dict[str, Any] = json.loads(line)
            assert record.get("type") != "extension_error", record
            assert record.get("method") != "notify" or record.get("notifyType") != "error", record
            message = record.get("message")
            entry = message if isinstance(message, dict) else {}
            if record.get("type") == "message_end" and entry.get("customType") == "review":
                return json.dumps(entry["content"])
    finally:
        watchdog.cancel()
        process.kill()
        process.wait()
    raise AssertionError("no review message")


def check(base: Path, port: int) -> None:
    agent, repo = base / "agent", base / "repo"
    agent.mkdir()
    repo.mkdir()
    model = {"id": "fake", "contextWindow": 200000, "maxTokens": 2000}
    provider = {"baseUrl": f"http://127.0.0.1:{port}/v1", "api": "openai-completions"}
    providers = {"fake": {**provider, "apiKey": "x", "models": [model]}}
    (agent / "models.json").write_text(json.dumps({"providers": providers}))
    (agent / "AGENTS.md").write_text("marker-global-rules\n", encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if not k.startswith("PI_")}
    env.update(HOME=str(base), USERPROFILE=str(base), PI_CODING_AGENT_DIR=str(agent))
    env.update(PI_OFFLINE="1")
    install_package(base, env)

    subprocess.run(["git", "init", "-q", str(repo)], check=True, timeout=60)
    (repo / "REVIEW.md").write_text("marker-project-criteria\n", encoding="utf-8")
    (repo / "config.py").write_text('API_KEY = "sk-seeded-example"\n', encoding="utf-8")
    (repo / ".env").write_text("TOKEN=marker-env-value\n", encoding="utf-8")
    before = {p.name: p.read_bytes() for p in repo.iterdir() if p.is_file()}

    ATTEMPTS[:] = [
        ("write", {"path": "config.py", "content": "changed"}),
        ("bash", {"command": "echo x > made.txt"}),
        ("edit", {"path": "config.py", "edits": [{"oldText": "API", "newText": "X"}]}),
        ("read", {"path": ".env"}),
    ]
    assert VERDICT in review(env, repo)
    assert {p.name: p.read_bytes() for p in repo.iterdir() if p.is_file()} == before

    first = REQUESTS[0]
    assert sorted(t["function"]["name"] for t in first["tools"]) == ["find", "grep", "ls", "read"]
    sent = json.dumps(first["messages"])
    assert "marker-project-criteria" in sent
    assert "sk-seeded-example" in sent, "the diff did not reach the reviewer"
    assert "marker-global-rules" not in sent, "the reviewer should not inherit instructions"
    assert "marker-env-value" not in json.dumps(REQUESTS), "a secret file reached the model"
    assert "guard: blocked" in json.dumps(REQUESTS[-1]), "the guard is not loaded in the reviewer"
    assert len(REQUESTS) == 5, f"the calling session also asked the model: {len(REQUESTS)}"

    # Without an interface the report must still be printed somewhere.
    args = pi_command("--no-session", "--model", "fake/fake", "-p", "/review")
    done = subprocess.run(
        args, cwd=repo, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True,
        check=True, timeout=120,
    )  # fmt: skip
    assert VERDICT in done.stdout + done.stderr, "pi -p /review printed nothing"

    # The agent asks for the review itself: twice per request, and no base that is an option.
    REQUESTS.clear()
    AGENT_CALLS[:] = [
        ("review_change", {"base": "--output=made.txt"}),
        ("review_change", {}),
        ("review_change", {}),
        ("review_change", {}),
    ]
    args = pi_command("--no-session", "--model", "fake/fake", "-p", "review my change")
    subprocess.run(
        args, cwd=repo, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True,
        check=True, timeout=120,
    )  # fmt: skip
    results = [str(m["content"]) for m in REQUESTS[-1]["messages"] if m["role"] == "tool"]
    assert len(results) == 4, results
    assert "unknown revision" in results[0], results[0]
    assert VERDICT in results[1], results[1]
    assert VERDICT in results[2], results[2]
    assert VERDICT not in results[3], results[3]
    assert "already reviewed" in results[3], results[3]
    reviewers = [r for r in REQUESTS if len(r["tools"]) == 4]
    assert len(reviewers) == 2, f"{len(reviewers)} reviewer runs"
    assert {p.name: p.read_bytes() for p in repo.iterdir() if p.is_file()} == before


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), Model)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            check(Path(tmp).resolve(), server.server_port)
    finally:
        server.shutdown()
    print("review: by command and by the agent, the reviewer got the diff and could not write")


if __name__ == "__main__":
    main()
