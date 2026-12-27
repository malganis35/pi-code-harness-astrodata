#!/usr/bin/env python3
"""Plan mode (pinned third-party package) inside the real Pi, with a fake model.

While planning, nothing in the project may change; the model writes its plan to the draft the
package names; only an approval over RPC lets it implement. Plan mode is off unless asked for.
Not a test of a sandbox: known ways around the shell filter are listed in docs/plan-mode.md.
Needs the network once, to fetch the pinned package.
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

DRAFT = "<draft>"
IMPLEMENT = "Implement here"
REQUESTS: list[dict[str, Any]] = []


def draft_path() -> str:
    """The only file the package lets the model change, as it tells the model."""
    for message in reversed(REQUESTS[-1]["messages"]):
        content = message.get("content")
        if isinstance(content, list):
            content = " ".join(str(part.get("text", "")) for part in content)
        text = str(content)
        found = re.search(r'\(as a JSON string\): ("[^"]*plan\.md")', text)
        if found:
            return str(json.loads(found.group(1)))
    raise AssertionError("the model was not told where to write its plan")


class Recorder(Model):
    """The scripted model of the guard test, keeping what Pi sends."""

    def do_POST(self) -> None:
        body = self.rfile.read(int(self.headers["content-length"]))
        REQUESTS.append(json.loads(body))
        if SCRIPT and SCRIPT[0][1].get("path") == DRAFT:
            SCRIPT[0] = (SCRIPT[0][0], {**SCRIPT[0][1], "path": draft_path()})
        self.reply()


def pinned() -> str:
    text = (ROOT / "bootstrap.sh").read_text(encoding="utf-8")
    found = re.search(r'^PLAN_SOURCE="(npm:[^"]+@[\d.]+)"$', text, re.MULTILINE)
    assert found, "bootstrap.sh does not pin the plan mode package"
    return found.group(1)


PLANNING: list[tuple[str, dict[str, Any]]] = [
    ("bash", {"command": "echo changed > data.txt"}),
    ("write", {"path": "data.txt", "content": "changed\n"}),
    ("edit", {"path": "data.txt", "edits": [{"oldText": "keep", "newText": "changed"}]}),
    ("bash", {"command": "cat data.txt"}),
    ("write", {"path": DRAFT, "content": "# Plan\n\n1. Write impl.txt\n"}),
    ("plan_mode_complete", {}),
]
IMPLEMENTING: tuple[str, dict[str, Any]] = ("write", {"path": "impl.txt", "content": "done\n"})


def print_mode(env: dict[str, str], work: Path) -> list[str]:
    done = subprocess.run(
        pi_command("--no-session", "--model", "fake/fake", "--mode", "json", "-p", "go"),
        cwd=work, env=env, stdin=subprocess.DEVNULL, capture_output=True, check=True, timeout=90,
        encoding="utf-8",
    )  # fmt: skip
    records = [json.loads(line) for line in done.stdout.splitlines()]
    return [
        json.dumps(r["result"]["content"]) for r in records if r.get("type") == "tool_execution_end"
    ]


def review(env: dict[str, str], work: Path, choice: str) -> None:
    """Plan over RPC, then answer the review dialog with the entry that starts with `choice`."""
    process = subprocess.Popen(
        pi_command("--no-session", "--model", "fake/fake", "--mode", "rpc"),
        cwd=work, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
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

    answered = False
    try:
        send({"type": "prompt", "message": "go"})
        for line in process.stdout:
            record: dict[str, Any] = json.loads(line)
            kind = record.get("type")
            assert kind != "extension_error", record
            if kind == "extension_ui_request" and record["method"] == "select":
                assert not answered, record
                assert not (work / "impl.txt").exists(), "implemented before the review"
                picked = [o for o in record["options"] if o.startswith(choice)]
                assert picked, record["options"]
                send({"type": "extension_ui_response", "id": record["id"], "value": picked[0]})
                answered = True
                if choice != IMPLEMENT:
                    send({"type": "prompt", "message": "do it anyway"})
            if kind == "agent_settled" and answered and not SCRIPT:
                break
    finally:
        watchdog.cancel()
        process.kill()
        process.wait()
    assert answered, "no review was asked"


def check(base: Path, port: int) -> None:
    agent = base / "agent"
    agent.mkdir()
    model = {"id": "fake", "contextWindow": 128000, "maxTokens": 2000}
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

    def project(name: str) -> Path:
        work = base / name
        work.mkdir()
        (work / "data.txt").write_text("keep\n", encoding="utf-8")
        REQUESTS.clear()
        return work

    # Not asked for: Pi works as before.
    work = project("normal")
    SCRIPT[:] = [IMPLEMENTING]
    print_mode(env, work)
    assert (work / "impl.txt").exists(), "plan mode is on without being asked for"

    planning = {**env, "PI_PLAN_MODE": "1"}

    # Without an interface: read-only, the plan is kept, and nobody approves it.
    work = project("print")
    SCRIPT[:] = [*PLANNING, IMPLEMENTING]
    results = print_mode(planning, work)
    assert (work / "data.txt").read_text(encoding="utf-8") == "keep\n", results
    assert not (work / "impl.txt").exists(), "implemented without an approval"
    assert any("keep" in r for r in results), results
    drafts = list((agent / "pi-plan-mode" / "drafts").rglob("plan.md"))
    assert any("impl.txt" in d.read_text(encoding="utf-8") for d in drafts), drafts

    # "Stay in Plan mode" keeps the project read-only, even when asked again.
    work = project("stay")
    SCRIPT[:] = [*PLANNING, IMPLEMENTING]
    review(planning, work, "Stay in Plan mode")
    assert not (work / "impl.txt").exists(), "implemented after the plan was not approved"
    assert (work / "data.txt").read_text(encoding="utf-8") == "keep\n"

    # An approval gives the tools back.
    work = project("approve")
    SCRIPT[:] = [*PLANNING, IMPLEMENTING]
    review(planning, work, IMPLEMENT)
    assert (work / "impl.txt").exists(), "approved plan was not implemented"


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), Recorder)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            check(Path(tmp).resolve(), server.server_port)
    finally:
        server.shutdown()
    print("plan-mode: nothing changes while planning; only an approval lets the model implement")


if __name__ == "__main__":
    main()
