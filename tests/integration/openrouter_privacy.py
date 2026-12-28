#!/usr/bin/env python3
"""Every OpenRouter request carries the `data_collection` choice: "deny" unless "allow" is
written in models.json, and nothing is sent when Pi rejects that file.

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


def openai_tool(model: str) -> list[tuple[str | None, object]]:
    events = openai_events(model)
    function = {"name": "ls", "arguments": "{}"}
    call = {"index": 0, "id": "call_1", "type": "function", "function": function}
    delta = {"role": "assistant", "tool_calls": [call]}
    chunk = dict(events[0][1])  # type: ignore[call-overload]
    chunk["choices"] = [{"index": 0, "delta": delta, "finish_reason": "tool_calls"}]
    return [(None, chunk), events[1]]


def anthropic_tool(model: str) -> list[tuple[str | None, object]]:
    events = anthropic_events(model)
    block = {"type": "tool_use", "id": "call_1", "name": "ls", "input": {}}
    start = {"type": "content_block_start", "index": 0, "content_block": block}
    delta = {"type": "input_json_delta", "partial_json": "{}"}
    change = {"type": "content_block_delta", "index": 0, "delta": delta}
    end = {"stop_reason": "tool_use", "stop_sequence": None}
    stop = {"type": "message_delta", "delta": end, "usage": {"output_tokens": 1}}
    return [
        events[0],
        ("content_block_start", start),
        ("content_block_delta", change),
        events[3],
        ("message_delta", stop),
        events[5],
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
                "tool_result": '"tool_result"' in json.dumps(body) or '"tool"' in json.dumps(body),
                "model": body["model"],
                "protocol": "anthropic" if anthropic else "openai",
                "provider": body.get("provider"),
            }
        )
        events = (anthropic_events if anthropic else openai_events)(body["model"])
        last = json.dumps(body["messages"][-1])
        if "USE_TOOL" in last and "tool_result" not in last:
            events = (anthropic_tool if anthropic else openai_tool)(body["model"])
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


def rpc_session(model: str, env: dict[str, str], work: Path, probe_free: bool) -> list[str]:
    """/privacy, three prompts (one with a tool), a side question and a compaction.

    Returns what Pi showed: notifications and error messages.
    """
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
    shown: list[str] = []
    try:

        def send(command: dict[str, str], done: str) -> dict[str, Any]:
            assert process.stdin
            assert process.stdout
            process.stdin.write(json.dumps(command) + "\n")
            process.stdin.flush()
            for line in process.stdout:
                record: dict[str, Any] = json.loads(line)
                assert record.get("type") != "extension_error", record
                message = record.get("message")
                if record.get("method") == "notify":
                    shown.append(str(message))
                if isinstance(message, dict) and message.get("errorMessage"):
                    shown.append(message["errorMessage"])
                name = record.get("command") if record.get("type") == "response" else None
                if done in (record.get("type"), name):
                    return record
            raise AssertionError(f"pi stopped before '{done}'")

        send({"type": "prompt", "message": "/privacy"}, "prompt")
        if probe_free:
            send({"type": "prompt", "message": "/free-models"}, "prompt")
        for text in ("question " * 200, "question " * 200, "USE_TOOL"):
            send({"type": "prompt", "message": text}, "agent_settled")
        send({"type": "prompt", "message": "/btw and this"}, "prompt")
        answer = send({"type": "compact"}, "compact")
        shown.append(f"compact success={answer.get('success')} {answer.get('error', '')}")
    finally:
        watchdog.cancel()
        process.stdin.close()
        process.kill()
        process.wait()
    return shown


def reviewer_like(model: str, env: dict[str, str], work: Path, extension: bool) -> None:
    """A second Pi as /review starts it: no extensions but the ones named."""
    named = ["-e", str(ROOT / "extensions" / "openrouter-privacy.ts")] if extension else []
    args = pi_command("--no-extensions", *named, "--no-session", "--model", f"openrouter/{model}")
    subprocess.run(
        [*args, "-p", "hello"],
        cwd=work,
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=90,
    )


def run(extension: bool, value: str | None) -> tuple[list[dict[str, Any]], list[str]]:
    """One full scenario with `data_collection` set to `value` (None: nothing written)."""
    REQUESTS.clear()
    shown: list[str] = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        base = Path(tmp)
        agent, work = base / "agent", base / "work"
        agent.mkdir()
        work.mkdir()
        url = f"http://127.0.0.1:{server.server_port}/v1"
        provider: dict[str, Any] = {"baseUrl": url}
        if value:
            provider["compat"] = {"openRouterRouting": {"data_collection": value}}
        (agent / "models.json").write_text(json.dumps({"providers": {"openrouter": provider}}))
        (agent / "settings.json").write_text(json.dumps({"compaction": {"keepRecentTokens": 50}}))
        # A rejected models.json loses the address: this keeps requests on the fake server,
        # and the dead proxy stops anything else from leaving the machine.
        redirect = base / "redirect.ts"
        redirect.write_text(
            f'export default (pi) => pi.registerProvider("openrouter", {{ baseUrl: "{url}" }});\n'
        )
        env = {k: v for k, v in os.environ.items() if not k.startswith(("PI_", "OPENROUTER"))}
        env.update(
            HOME=str(base),
            USERPROFILE=str(base),
            PI_CODING_AGENT_DIR=str(agent),
            PI_OFFLINE="1",
            OPENROUTER_API_KEY="fake-not-a-key",
            HTTP_PROXY="http://127.0.0.1:9",
            HTTPS_PROXY="http://127.0.0.1:9",
            NO_PROXY="127.0.0.1",
        )
        try:
            if extension:
                install_package(base, env)
            subprocess.run(
                pi_command("install", str(redirect)),
                env=env,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                check=True,
                timeout=120,
            )
            for model in MODELS:
                shown += rpc_session(model, env, work, probe_free=value == "denny")
                reviewer_like(model, env, work, extension)
        finally:
            server.shutdown()
            server.server_close()
    return list(REQUESTS), shown


def check(extension: bool, value: str | None, expected: str) -> str | None:
    """Return why the scenario fails, or None."""
    requests, shown = run(extension, value)
    seen = sorted({str((r["provider"] or {}).get("data_collection")) for r in requests})
    print(f"  configured={value!s:6} requests={len(requests):2} data_collection={seen}")
    if expected == "nothing sent":
        if requests:
            return f"{value}: {len(requests)} request(s) left although models.json is rejected"
        if not any("models.json" in text and "allow or deny" in text for text in shown):
            return f"{value}: no clear error shown: {shown}"
        if not any("BLOCKED" in text for text in shown):
            return f"{value}: /privacy does not say BLOCKED"
        if not any(text.startswith("free-models: Pi rejected") for text in shown):
            return f"{value}: /free-models did not refuse to probe: {shown}"
        return None
    for protocol in ("anthropic", "openai"):
        mine = [r for r in requests if r["protocol"] == protocol]
        # 2 turns, a tool call and its result, a side question, a compaction, the reviewer.
        if len(mine) < 7 or not any(r["tool_result"] for r in mine):
            return f"{value}: {protocol} got {len(mine)} requests"
    if seen != [expected]:
        return f"{value}: expected data_collection={expected}, got {seen}"
    if not any(f"data collection: {expected.upper()}" in text for text in shown):
        return f"{value}: /privacy does not say {expected.upper()}: {shown}"
    return None


def main(argv: list[str]) -> int:
    extension = "--without-extension" not in argv
    scenarios = [("deny", "deny"), (None, "deny"), ("allow", "allow"), ("denny", "nothing sent")]
    problems = [p for value, expected in scenarios if (p := check(extension, value, expected))]
    for problem in problems:
        print(f"privacy: {problem}", file=sys.stderr)
    if problems:
        return 1
    print("privacy: deny by default, allow only when written, nothing sent from a rejected file")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
