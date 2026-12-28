#!/usr/bin/env python3
"""The hooks, inside the real Pi: a fake model writes files, the disk says which hooks ran.

No network, no model, no cost. Each hook is a small Python script that appends to a log.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests" / "integration"))
import guard  # noqa: E402
from openrouter_privacy import install_package  # noqa: E402

# Appends its name and argument to the log, then exits with the given code.
HOOK = """
import sys
log, name, code = sys.argv[1], sys.argv[2], int(sys.argv[3])
with open(log, "a", encoding="utf-8") as out:
    out.write(" ".join([name, *sys.argv[4:]]) + "\\n")
print(name + "-says-no")
sys.exit(code)
"""
REQUESTS: list[str] = []


class Model(guard.Model):
    """The scripted model, keeping what it was sent."""

    def do_POST(self) -> None:
        REQUESTS.append(self.rfile.read(int(self.headers["content-length"])).decode())
        self.reply()


def check(base: Path, port: int) -> None:
    agent, work = base / "agent", base / "work"
    agent.mkdir()
    (work / ".pi").mkdir(parents=True)
    log, script = base / "hooks.log", base / "hook.py"
    script.write_text(HOOK, encoding="utf-8")

    def hook(event: str, name: str, code: int = 0, **more: str) -> dict[str, object]:
        command = [sys.executable, str(script), str(log), name, str(code)]
        if event == "after_edit":
            command.append("{file}")
        return {"event": event, "command": command, **more}

    user = [
        hook("session_start", "start"),
        hook("after_edit", "lint", 1, match="**/*.sql"),
        hook("before_settle", "parse", 1, match="models/**"),
        hook("needs_attention", "ring"),
    ]
    (agent / "harness.json").write_text(json.dumps({"hooks": user}))
    project = {"hooks": [hook("session_start", "project")]}
    (work / ".pi" / "harness.json").write_text(json.dumps(project))

    model = {"id": "fake", "contextWindow": 32000, "maxTokens": 2000}
    provider = {"baseUrl": f"http://127.0.0.1:{port}/v1", "api": "openai-completions"}
    providers = {"fake": {**provider, "apiKey": "x", "models": [model]}}
    (agent / "models.json").write_text(json.dumps({"providers": providers}))
    env = {k: v for k, v in os.environ.items() if not k.startswith("PI_")}
    env.update(HOME=str(base), USERPROFILE=str(base), PI_CODING_AGENT_DIR=str(agent))
    env.update(PI_OFFLINE="1")
    install_package(base, env)

    def run(answers: list[bool] | None) -> list[str]:
        log.write_text("", encoding="utf-8")
        REQUESTS.clear()
        guard.SCRIPT[:] = [("write", {"path": "models/a.sql", "content": "select 1"})]
        guard.pi_session(env, work, answers, linger=3)
        return log.read_text(encoding="utf-8").split("\n")[:-1]

    # Without an interface, hooks the user has not seen do not run.
    assert run(None) == []

    # Refused: nothing runs.
    assert run([False]) == []

    # Accepted, and the end hooks allowed: all four run, the project's hook does not.
    ran = run([True, True])
    names = [line.split()[0] for line in ran]
    assert "start" in names, ran
    assert "ring" in names, ran
    assert "project" not in names, ran
    assert any(line.startswith("lint ") and line.endswith("a.sql") for line in ran), ran
    # Three rounds sent back to the model, and the run that gives up.
    assert names.count("parse") == 4, ran
    assert any("lint-says-no" in body for body in REQUESTS), "the after_edit failure was lost"
    assert any("still failing after 3" in body or "attempt 3 of 3" in body for body in REQUESTS)

    # Accepted before: not asked again, and without an interface the end hooks do not run.
    names = [line.split()[0] for line in run(None)]
    assert "start" in names, names
    assert "lint" in names, names
    assert "parse" not in names, names


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), Model)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            check(Path(tmp).resolve(), server.server_port)
    finally:
        server.shutdown()
    print("hooks: ran when accepted, stopped at the limit, project hooks ignored")


if __name__ == "__main__":
    main()
