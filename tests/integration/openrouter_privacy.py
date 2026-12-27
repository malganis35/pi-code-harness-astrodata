#!/usr/bin/env python3
"""With `data_collection: deny` in models.json, every OpenRouter request must carry it.

Runs the real Pi against a local fake server with a fake key: no network, no cost.
Covers both wire protocols, a normal turn, a side question (/btw) and a compaction. The
package is installed with `pi install` from a copy without node_modules, as on a user's machine.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
PI_JS = ROOT / "node_modules" / "@earendil-works" / "pi-coding-agent" / "dist" / "cli.js"
MODELS = ["anthropic/claude-sonnet-4.5", "qwen/qwen3-coder"]
REQUESTS: list[dict[str, Any]] = []


def openai_events(model: str) -> list[tuple[str | None, object]]:
    base = {"id": "x", "object": "chat.completion.chunk", "created": 0, "model": model}
    delta = {"role": "assistant", "content": "summary " * 20}
    return [
        (None, {**base, "choices": [{"index": 0, "delta": delta, "finish_reason": "stop"}]}),
        (None, "[DONE]"),
    ]


def anthropic_events(model: str) -> list[tuple[str | None, object]]:
    message: dict[str, object] = {
        "id": "x",
        "type": "message",
        "role": "assistant",
        "model": model,
        "content": [],
        "stop_reason": None,
        "stop_sequence": None,
        "usage": {"input_tokens": 1, "output_tokens": 1},
    }
    text = {"type": "text_delta", "text": "summary " * 20}
    end = {"stop_reason": "end_turn", "stop_sequence": None}
    return [
        ("message_start", {"type": "message_start", "message": message}),
        (
            "content_block_start",
            {
                "type": "content_block_start",
                "index": 0,
                "content_block": {"type": "text", "text": ""},
            },
        ),
        ("content_block_delta", {"type": "content_block_delta", "index": 0, "delta": text}),
        ("content_block_stop", {"type": "content_block_stop", "index": 0}),
        ("message_delta", {"type": "message_delta", "delta": end, "usage": {"output_tokens": 1}}),
        ("message_stop", {"type": "message_stop"}),
    ]


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *args: object) -> None:
        pass

    def do_GET(self) -> None:
        self.send_error(404)

    def do_POST(self) -> None:
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        anthropic = "/messages" in self.path
        REQUESTS.append(
            {
                "model": body["model"],
                "protocol": "anthropic" if anthropic else "openai",
                "provider": body.get("provider"),
            }
        )
        events = (anthropic_events if anthropic else openai_events)(body["model"])
        self.send_response(200)
        self.send_header("content-type", "text/event-stream")
        self.end_headers()
        for name, data in events:
            text = data if isinstance(data, str) else json.dumps(data)
            prefix = f"event: {name}\n" if name else ""
            self.wfile.write(f"{prefix}data: {text}\n\n".encode())


def pi_command(*args: str) -> list[str]:
    node = shutil.which("node")
    assert node, "node is required"
    return [node, str(PI_JS), *args]


def install_package(base: Path, env: dict[str, str]) -> None:
    package = base / "package"
    shutil.copytree(ROOT / "extensions", package / "extensions")
    shutil.copytree(ROOT / "prompts", package / "prompts")
    shutil.copytree(ROOT / "skills", package / "skills")
    shutil.copy(ROOT / "package.json", package)
    subprocess.run(
        pi_command("install", str(package)),
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        check=True,
        timeout=120,
    )


def rpc_session(model: str, env: dict[str, str], work: Path) -> None:
    """Two prompts, one side question and one compaction in RPC mode."""
    args = pi_command("--mode", "rpc", "--no-session", "--model", f"openrouter/{model}")
    process = subprocess.Popen(
        args,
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

        def send(command: dict[str, str], done: str) -> dict[str, Any]:
            assert process.stdin
            assert process.stdout
            process.stdin.write(json.dumps(command) + "\n")
            process.stdin.flush()
            for line in process.stdout:
                record: dict[str, Any] = json.loads(line)
                name = record.get("command") if record.get("type") == "response" else None
                if done in (record.get("type"), name):
                    return record
            raise AssertionError(f"pi stopped before '{done}'")

        for _ in range(2):
            send({"type": "prompt", "message": "question " * 200}, "agent_settled")
        send({"type": "prompt", "message": "/btw and this"}, "prompt")
        answer = send({"type": "compact"}, "compact")
        assert answer.get("success"), answer
    finally:
        watchdog.cancel()
        process.stdin.close()
        process.kill()
        process.wait()


def run(extension: bool) -> list[dict[str, Any]]:
    REQUESTS.clear()
    server = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        base = Path(tmp)
        agent, work = base / "agent", base / "work"
        agent.mkdir()
        work.mkdir()
        routing = {"openRouterRouting": {"data_collection": "deny"}}
        provider = {"baseUrl": f"http://127.0.0.1:{server.server_port}/v1", "compat": routing}
        (agent / "models.json").write_text(json.dumps({"providers": {"openrouter": provider}}))
        (agent / "settings.json").write_text(json.dumps({"compaction": {"keepRecentTokens": 50}}))
        env = {k: v for k, v in os.environ.items() if not k.startswith(("PI_", "OPENROUTER"))}
        env.update(
            HOME=str(base),
            USERPROFILE=str(base),
            PI_CODING_AGENT_DIR=str(agent),
            PI_OFFLINE="1",
            OPENROUTER_API_KEY="fake-not-a-key",
        )
        try:
            if extension:
                install_package(base, env)
            for model in MODELS:
                rpc_session(model, env, work)
        finally:
            server.shutdown()
            server.server_close()
    return list(REQUESTS)


def unrestricted(requests: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [r for r in requests if (r["provider"] or {}).get("data_collection") != "deny"]


def main(argv: list[str]) -> int:
    extension = "--without-extension" not in argv
    requests = run(extension)
    for request in requests:
        print(f"  {request['protocol']:9} {request['model']:30} {request['provider']}")
    for protocol in ("anthropic", "openai"):
        count = sum(r["protocol"] == protocol for r in requests)
        expected = "2 turns, a side question and a compaction"
        assert count >= 4, f"{protocol}: expected {expected}, got {count} requests"
    bad = unrestricted(requests)
    if bad:
        print(f"privacy: {len(bad)} request(s) without data_collection=deny", file=sys.stderr)
        return 1
    print(f"privacy: all {len(requests)} OpenRouter requests carry data_collection=deny")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
