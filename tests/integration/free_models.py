#!/usr/bin/env python3
"""`/free-models` inside the real Pi, against a fake OpenRouter: only models that answer are
offered, and the chosen one becomes the model of the session. No network, no cost.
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

MODELS = {"test/ok:free": 200, "test/busy:free": 429, "test/refused:free": 404}
PROBES: list[dict[str, Any]] = []


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *args: object) -> None:
        pass

    def reply(self, status: int, body: object) -> None:
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())

    def do_GET(self) -> None:
        listed = [{"id": i, "supported_parameters": ["tools"]} for i in MODELS]
        self.reply(200, {"data": listed})

    def do_POST(self) -> None:
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        PROBES.append({**body, "authorization": self.headers.get("authorization")})
        status = MODELS[body["model"]]
        error = {"error": {"message": "blocked by your data policy"}}
        self.reply(status, {"choices": [{}]} if status == 200 else error)


def session(env: dict[str, str], work: Path) -> tuple[list[str], str, str]:
    """Return the offered choices, the model afterwards and the report."""
    args = pi_command("--mode", "rpc", "--no-session", "--model", "openrouter/test/busy:free")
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

    options: list[str] = []
    report = ""
    try:
        send({"type": "prompt", "message": "/free-models"})
        for line in process.stdout:
            record: dict[str, Any] = json.loads(line)
            assert record.get("type") != "extension_error", record
            if record.get("method") == "select":
                options = record["options"]
                reply = {"type": "extension_ui_response", "id": record["id"]}
                send({**reply, "value": options[0]})
            if record.get("method") == "notify":
                report += record["message"] + "\n"
                if record["message"].startswith("Now using"):
                    send({"type": "get_state"})
            if record.get("command") == "get_state":
                return options, record["data"]["model"]["id"], report
    finally:
        watchdog.cancel()
        process.kill()
        process.wait()
    raise AssertionError(f"pi stopped early: {report}")


def check(base: Path, port: int, value: str | None) -> None:
    agent, work = base / "agent", base / "work"
    agent.mkdir()
    work.mkdir()
    models = [{"id": i, "api": "openai-completions"} for i in MODELS]
    provider: dict[str, Any] = {"baseUrl": f"http://127.0.0.1:{port}/v1", "models": models}
    if value:
        provider["compat"] = {"openRouterRouting": {"data_collection": value}}
    (agent / "models.json").write_text(json.dumps({"providers": {"openrouter": provider}}))
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PI_", "OPENROUTER"))}
    env.update(HOME=str(base), USERPROFILE=str(base), PI_CODING_AGENT_DIR=str(agent))
    env.update(PI_OFFLINE="1", OPENROUTER_API_KEY="fake-not-a-key")
    install_package(base, env)

    options, model, report = session(env, work)
    assert options == ["test/ok:free"], (options, report)
    assert model == "test/ok:free"
    assert "busy" in report
    assert "privacy settings" in report
    assert len(PROBES) == 3
    for probe in PROBES:
        assert probe["authorization"] == "Bearer fake-not-a-key"
        assert probe["provider"] == {"data_collection": "deny"}

    # Without an interface: the list is printed, nothing is chosen.
    args = pi_command("--no-session", "--model", "openrouter/test/busy:free", "-p", "/free-models")
    done = subprocess.run(
        args, cwd=work, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True,
        check=True, timeout=90,
    )  # fmt: skip
    assert "test/ok:free" in done.stdout + done.stderr


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            check(Path(tmp).resolve(), server.server_port, "deny")
        # Nothing written in models.json: the probes must still ask for "deny".
        PROBES.clear()
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            check(Path(tmp).resolve(), server.server_port, None)
    finally:
        server.shutdown()
    print("free-models: only answering models are offered, and the choice is applied")


if __name__ == "__main__":
    main()
