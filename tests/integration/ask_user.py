#!/usr/bin/env python3
"""`ask_user_question` (pinned third-party package) inside the real Pi, with a fake model.

Over RPC the questions arrive as dialogs; the answers must reach the model. Without an
interface the tool must not be offered. Needs the network once, to fetch the pinned package.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests" / "integration"))
from guard import SCRIPT, Model  # noqa: E402
from openrouter_privacy import install_package, pi_command  # noqa: E402

TOOL = "ask_user_question"
REQUESTS: list[dict[str, Any]] = []


class Recorder(Model):
    """The scripted model of the guard test, keeping what Pi sends."""

    def do_POST(self) -> None:
        body = self.rfile.read(int(self.headers["content-length"]))
        REQUESTS.append(json.loads(body))
        self.reply()


def options(*labels: str) -> list[dict[str, str]]:
    return [{"label": label, "description": f"about {label}"} for label in labels]


QUESTIONS = {
    "questions": [
        {"question": "Which database?", "header": "DB", "options": options("Postgres", "SQLite")},
        {
            "question": "Which extras?",
            "header": "Extras",
            "multiSelect": True,
            "options": options("Cache", "Logs", "Tests"),
        },
    ]
}


def pinned() -> str:
    text = (ROOT / "bootstrap.sh").read_text(encoding="utf-8")
    found = re.search(r'^ASK_SOURCE="(npm:[^"]+@[\d.]+)"$', text, re.MULTILINE)
    assert found, "bootstrap.sh does not pin the question package"
    return found.group(1)


def ask(env: dict[str, str], work: Path, cancel: bool) -> str:
    """Run one prompt over RPC and return what the tool gave the model."""
    args = pi_command("--no-session", "--model", "fake/fake", "--mode", "rpc")
    process = subprocess.Popen(
        args, cwd=work, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
        encoding="utf-8",
    )  # fmt: skip
    assert process.stdin
    assert process.stdout
    watchdog = threading.Timer(90, process.kill)
    watchdog.start()

    def send(message: dict[str, Any]) -> None:
        assert process.stdin
        process.stdin.write(json.dumps(message) + "\n")
        process.stdin.flush()

    result = ""
    try:
        send({"type": "prompt", "message": "go"})
        for line in process.stdout:
            record: dict[str, Any] = json.loads(line)
            kind = record.get("type")
            assert kind != "extension_error", record
            if kind == "tool_execution_end":
                result = json.dumps(record["result"]["content"])
            if kind == "agent_settled":
                break
            if kind != "extension_ui_request" or record["method"] not in ("select", "input"):
                continue
            reply = {"type": "extension_ui_response", "id": record["id"]}
            if cancel:
                send({**reply, "cancelled": True})
            elif record["method"] == "select":
                send({**reply, "value": record["options"][1]})
            else:
                send({**reply, "value": "1,3; my own words"})
    finally:
        watchdog.cancel()
        process.kill()
        process.wait()
    return result


def check(base: Path, port: int) -> None:
    agent, work = base / "agent", base / "work"
    agent.mkdir()
    work.mkdir()
    model = {"id": "fake", "contextWindow": 32000, "maxTokens": 2000}
    provider = {"baseUrl": f"http://127.0.0.1:{port}/v1", "api": "openai-completions"}
    providers = {"fake": {**provider, "apiKey": "x", "models": [model]}}
    (agent / "models.json").write_text(json.dumps({"providers": providers}))
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PI_", "XDG_"))}
    env.update(HOME=str(base), USERPROFILE=str(base), PI_CODING_AGENT_DIR=str(agent))
    install_package(base, env)
    subprocess.run(
        pi_command("install", pinned()),
        env=env, stdin=subprocess.DEVNULL, capture_output=True, check=True, timeout=180,
    )  # fmt: skip
    env.update(PI_OFFLINE="1")

    SCRIPT[:] = [(TOOL, QUESTIONS)]
    answered = ask(env, work, cancel=False)
    for expected in ("Which database?", "SQLite", "Cache", "Tests", "my own words"):
        assert expected in answered, answered
    assert "Logs" not in answered, answered

    SCRIPT[:] = [(TOOL, QUESTIONS)]
    declined = ask(env, work, cancel=True)
    assert "declined" in declined.lower(), declined
    assert "SQLite" not in declined, declined

    REQUESTS.clear()
    subprocess.run(
        pi_command("--no-session", "--model", "fake/fake", "-p", "hello"),
        cwd=work, env=env, stdin=subprocess.DEVNULL, capture_output=True, check=True, timeout=90,
    )  # fmt: skip
    offered = [t["function"]["name"] for t in REQUESTS[0]["tools"]]
    assert "bash" in offered, offered
    assert TOOL not in offered, "offered without an interface"


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), Recorder)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            check(Path(tmp).resolve(), server.server_port)
    finally:
        server.shutdown()
    print("ask-user: answers and refusals reach the model; no question without an interface")


if __name__ == "__main__":
    main()
