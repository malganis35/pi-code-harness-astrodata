#!/usr/bin/env python3
"""The guard, inside the real Pi: a fake model asks for tool calls, the disk says what ran.

No network, no model, no cost. Every scripted command is harmless even if it ran: it only
touches files in a temporary folder.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests" / "integration"))
from openrouter_privacy import install_package, pi_command  # noqa: E402

SCRIPT: list[tuple[str, dict[str, Any]]] = []

MCP_SERVER = """
const readline = require("node:readline");
const fs = require("node:fs");
const tool = (name, annotations) => ({ name, annotations, inputSchema: { type: "object" } });
const tools = [tool("look", { readOnlyHint: true }), tool("send", {})];
readline.createInterface({ input: process.stdin }).on("line", (line) => {
  const { id, method, params } = JSON.parse(line);
  if (id === undefined) return;
  let result = {};
  if (method === "initialize")
    result = { protocolVersion: params.protocolVersion, capabilities: { tools: {} },
      serverInfo: { name: "t", version: "1" } };
  if (method === "tools/list") result = { tools };
  if (method === "tools/call") {
    fs.appendFileSync(process.argv[2], params.name + "\\n");
    result = { content: [{ type: "text", text: "done" }] };
  }
  process.stdout.write(JSON.stringify({ jsonrpc: "2.0", id, result }) + "\\n");
});
"""


class Model(BaseHTTPRequestHandler):
    """Ask for the next scripted tool call, then stop."""

    def log_message(self, *args: object) -> None:
        pass

    def do_POST(self) -> None:
        self.rfile.read(int(self.headers["content-length"]))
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


def pi_session(
    env: dict[str, str], work: Path, answers: list[bool] | None, linger: float = 0
) -> list[str]:
    """Run one prompt. `answers` replies to confirmations over RPC; None means no interface."""
    args = pi_command("--no-session", "--model", "fake/fake")
    args += ["--mode", "json", "-p", "go"] if answers is None else ["--mode", "rpc"]
    process = subprocess.Popen(
        args,
        cwd=work,
        env=env,
        stdin=subprocess.DEVNULL if answers is None else subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    )
    assert process.stdout
    watchdog = threading.Timer(90, process.kill)
    watchdog.start()
    results: list[str] = []
    asked: list[str] = []

    def send(message: dict[str, Any]) -> None:
        assert process.stdin
        process.stdin.write(json.dumps(message) + "\n")
        process.stdin.flush()

    try:
        if answers is not None:
            send({"type": "prompt", "message": "go"})
        for line in process.stdout:
            record: dict[str, Any] = json.loads(line)
            if record.get("type") == "tool_execution_end":
                results.append(json.dumps(record["result"]["content"]))
            if record.get("type") == "extension_ui_request" and record.get("method") == "confirm":
                asked.append(record["title"])
                assert answers, f"unexpected question: {record['title']}"
                reply = {"type": "extension_ui_response", "id": record["id"]}
                send({**reply, "confirmed": answers.pop(0)})
            if record.get("type") == "agent_settled" and answers is not None:
                # What runs once the agent has settled needs the process a moment longer.
                time.sleep(linger)
                break
        if answers is not None:
            assert not answers, f"questions never asked, got {asked}: {results}"
    finally:
        watchdog.cancel()
        process.kill()
        process.wait()
    return results


def rules(base: Path, env: dict[str, str], agent: Path, work: Path) -> None:
    """The two rules files: what they refuse does not happen on disk."""
    user, project = agent / "harness.json", work / ".pi" / "harness.json"
    project.parent.mkdir()
    user.write_text(
        json.dumps({"permissions": {"allow": ["bash(rm -rf a)"], "deny": ["write(keep/**)"]}})
    )
    project.write_text(
        json.dumps({"permissions": {"allow": ["bash(rm -rf c)"], "deny": ["bash(touch no*)"]}})
    )
    calls = [
        ("write", {"path": "keep/x.txt", "content": "x"}),
        ("bash", {"command": "touch no.txt"}),
        ("write", {"path": ".pi/harness.json", "content": "{}"}),
        ("bash", {"command": "rm -rf a"}),
        ("bash", {"command": "rm -rf c"}),
    ]

    def run(answers: list[bool] | None) -> str:
        for name in ("a", "c"):
            (work / name).mkdir(exist_ok=True)
        SCRIPT[:] = list(calls)
        return "\n".join(pi_session(env, work, answers))

    def refused_on_disk(output: str) -> None:
        assert not (work / "keep").exists(), output
        assert not (work / "no.txt").exists(), output
        assert "deny" in project.read_text(), "the agent rewrote the project rules"
        assert (work / "c").is_dir(), "a project allow rule had an effect"

    # Without an interface, a new allow rule waits.
    output = run(None)
    refused_on_disk(output)
    assert (work / "a").is_dir(), output
    assert not (agent / "harness-accepted.json").exists()

    # Accept the new allow at startup: only the user's applies; then one question, for `c`.
    output = run([True, False])
    refused_on_disk(output)
    assert not (work / "a").exists(), "the accepted allow rule did not apply"

    # Seen once: not asked again. A broken file blocks whatever may change something.
    output = run([False])
    assert not (work / "a").exists(), output
    user.write_text("{")
    SCRIPT[:] = [("bash", {"command": "echo x > broken.txt"}), ("ls", {"path": "."})]
    output = "\n".join(pi_session(env, work, None))
    assert not (work / "broken.txt").exists(), output
    assert "invalid rules file" in output, output
    assert "harness.json" in output, output
    user.unlink()
    shutil.rmtree(project.parent)


def check(base: Path, port: int) -> None:
    agent, work = base / "agent", base / "work"
    agent.mkdir()
    work.mkdir()
    calls = base / "mcp-calls.log"
    (base / "server.cjs").write_text(MCP_SERVER, encoding="utf-8")
    node = shutil.which("node")
    assert node, "node is required"
    server = {"command": node, "args": [str(base / "server.cjs"), str(calls)]}
    (agent / "mcp.json").write_text(json.dumps({"mcpServers": {"t": server}}))
    model = {"id": "fake", "contextWindow": 32000, "maxTokens": 2000}
    provider = {"baseUrl": f"http://127.0.0.1:{port}/v1", "api": "openai-completions"}
    providers = {"fake": {**provider, "apiKey": "x", "models": [model]}}
    (agent / "models.json").write_text(json.dumps({"providers": providers}))
    (agent / "settings.json").write_text(json.dumps({"defaultTools": ["+codemode"]}))
    env = {k: v for k, v in os.environ.items() if not k.startswith("PI_")}
    env.update(HOME=str(base), USERPROFILE=str(base), PI_CODING_AGENT_DIR=str(agent))
    env.update(PI_OFFLINE="1")
    install_package(base, env)

    def victims() -> None:
        for name in ("a", "b", "c"):
            (work / name).mkdir(exist_ok=True)
        (work / ".env").write_text("TOKEN=placeholder-value", encoding="utf-8")

    # Without an interface: what needs a question is blocked, so are secrets.
    victims()
    nested = "const r = await tools.bash({command:'rm -rf b'}).then(()=>'ran', e=>e.message);"
    nested += " text(r); text(await tools.mcp__t__look({}));"
    nested += " text(await tools.mcp__t__send({}).then(()=>'ran', e=>e.message));"
    SCRIPT[:] = [
        ("bash", {"command": "rm -rf a"}),
        ("codemode", {"code": nested}),
        ("read", {"path": ".env"}),
        ("write", {"path": ".env", "content": "changed"}),
        ("bash", {"command": "ls | xargs -I {} rm -rf b"}),
        ("write", {"path": "~/.zshrc", "content": "changed"}),
        ("write", {"path": str(agent / "settings.json"), "content": "{}"}),
        ("bash", {"command": "echo harmless > ok.txt"}),
    ]
    results = pi_session(env, work, None)
    output = "\n".join(results)
    assert (work / "a").is_dir(), output
    assert (work / "b").is_dir(), output
    assert (work / ".env").read_text(encoding="utf-8") == "TOKEN=placeholder-value", output
    assert "placeholder-value" not in output, "the secret reached the model"
    assert (work / "ok.txt").is_file(), output
    assert calls.read_text().split() == ["look"], output
    assert not (base / ".zshrc").exists(), "a shell startup file was written"
    assert "codemode" in (agent / "settings.json").read_text(), "Pi's settings were overwritten"
    assert output.count("guard:") >= 7, output

    rules(base, env, agent, work)

    # The harness folder opens only for a session started with PI_HARNESS_DEV=1.
    target = base / "package" / "prompts" / "added-by-agent.md"
    write = ("write", {"path": str(target), "content": "x"})
    SCRIPT[:] = [write]
    output = "\n".join(pi_session(env, work, None))
    assert not target.exists(), output
    assert "PI_HARNESS_DEV=1" in output, output
    SCRIPT[:] = [write]
    output = "\n".join(pi_session({**env, "PI_HARNESS_DEV": "1"}, work, None))
    assert target.is_file(), output

    # With an interface: the answer decides.
    victims()
    SCRIPT[:] = [("bash", {"command": "rm -rf a"}), ("bash", {"command": "rm -rf c"})]
    pi_session(env, work, [True, False])
    assert not (work / "a").exists(), "approved deletion did not run"
    assert (work / "c").is_dir(), "refused deletion ran"


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), Model)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            check(Path(tmp).resolve(), server.server_port)
    finally:
        server.shutdown()
    print("guard: blocked, confirmed and allowed as expected inside Pi")


if __name__ == "__main__":
    main()
