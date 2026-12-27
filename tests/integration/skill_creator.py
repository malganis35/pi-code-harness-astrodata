#!/usr/bin/env python3
"""A skill goes from creation to the gate, activation and a trial, inside the real Pi.

A fake model and a fake scanner.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests" / "integration"))
from openrouter_privacy import PI_JS, install_package  # noqa: E402
from skill_gate import REQUESTS, SCANNER, Model, session  # noqa: E402

BODY = "Start every answer with the word marker-of-the-skill."
DESCRIPTION = "Write release notes. Use when the user asks for release notes."


def check(base: Path, port: int) -> None:
    agent, work = base / "agent", base / "work"
    agent.mkdir()
    work.mkdir()
    (base / "scanner.cjs").write_text(SCANNER, encoding="utf-8")
    model = {"id": "fake", "contextWindow": 32000, "maxTokens": 2000}
    provider = {"baseUrl": f"http://127.0.0.1:{port}/v1", "api": "openai-completions"}
    providers = {"fake": {**provider, "apiKey": "x", "models": [model]}}
    (agent / "models.json").write_text(json.dumps({"providers": providers}))
    settings = {"defaultProvider": "fake", "defaultModel": "fake"}
    (agent / "settings.json").write_text(json.dumps(settings))
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PI_", "OPENROUTER"))}
    env.update(HOME=str(base), USERPROFILE=str(base), PI_CODING_AGENT_DIR=str(agent))
    env.update(PI_OFFLINE="1", PI_SKILLSPECTOR=str(base / "scanner.cjs"))
    env.update(SKILL_CREATOR_PI=str(PI_JS))
    install_package(base, env)
    script = base / "package" / "skills" / "skill-creator" / "creator.py"

    def creator(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(script), *args],
            cwd=work,
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=300,
            check=False,
        )

    assert creator("new", "release-notes", DESCRIPTION).returncode == 0
    folder = base / ".agents" / "skills-quarantine" / "release-notes"
    page = folder / "SKILL.md"
    head = page.read_text(encoding="utf-8").split("\n# ")[0]
    page.write_text(f"{head}\n{BODY}\n", encoding="utf-8", newline="\n")
    checked = creator("check", str(folder))
    assert checked.returncode == 0, checked.stdout

    cases = [{"prompt": "notes please", "expect": ["done"]}]
    (work / "cases.json").write_text(json.dumps(cases), encoding="utf-8")
    early = creator("try", "release-notes", "cases.json")
    assert early.returncode == 1, "a skill the gate never saw was run"
    assert "/skill-gate release-notes" in early.stderr, early.stderr

    session(env, work, ["/skill-gate release-notes"])
    REQUESTS.clear()
    tried = creator("try", "release-notes", "cases.json")
    assert tried.returncode == 0, tried.stdout + tried.stderr
    assert "with the skill 1/1, without it 1/1" in tried.stdout, tried.stdout
    with_skill, without = REQUESTS
    assert "marker-of-the-skill" in with_skill, "the skill did not reach the model"
    assert "marker-of-the-skill" not in without
    assert "<name>release-notes</name>" not in without, "the run without skills still offers it"
    assert (work / "artifacts" / "skill-release-notes-report.html").is_file()


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), Model)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            check(Path(tmp).resolve(), server.server_port)
    finally:
        server.shutdown()
    print("skill-creator: created, gated, activated and tried with and without")


if __name__ == "__main__":
    main()
