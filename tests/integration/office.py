#!/usr/bin/env python3
"""The office skills inside the real Pi: the model is told about them and their scripts run.

A fake model. uv downloads the three pinned libraries once (cache after that).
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
from openrouter_privacy import install_package  # noqa: E402
from skill_gate import REQUESTS, Model, session  # noqa: E402

SPECS = {
    "word/word.py": ("report.docx", {"blocks": [{"paragraph": "marker"}]}),
    "powerpoint/slides.py": ("deck.pptx", {"title": "marker", "slides": []}),
    "excel/sheet.py": (
        "book.xlsx",
        {"sheets": [{"name": "S", "header": ["marker"], "rows": [["=A1"]]}]},
    ),
}


def check(base: Path, port: int) -> None:
    agent, work = base / "agent", base / "work"
    agent.mkdir()
    work.mkdir()
    model = {"id": "fake", "contextWindow": 32000, "maxTokens": 2000}
    provider = {"baseUrl": f"http://127.0.0.1:{port}/v1", "api": "openai-completions"}
    providers = {"fake": {**provider, "apiKey": "x", "models": [model]}}
    (agent / "models.json").write_text(json.dumps({"providers": providers}))
    cache = subprocess.run(
        ["uv", "cache", "dir"], capture_output=True, text=True, check=True
    ).stdout.strip()
    env = {k: v for k, v in os.environ.items() if not k.startswith("PI_")}
    env.update(HOME=str(base), USERPROFILE=str(base), PI_CODING_AGENT_DIR=str(agent))
    env.update(PI_OFFLINE="1", UV_CACHE_DIR=cache)
    install_package(base, env)

    session(env, work, ["hello"])
    system = json.dumps(json.loads(REQUESTS[0])["messages"][0])
    for name in ("word", "powerpoint", "excel", "html-artifact"):
        assert f"<name>{name}</name>" in system, f"{name} not offered to the model"

    # The scripts run from the installed package, outside any Python project.
    for script, (out, content) in SPECS.items():
        (work / "spec.json").write_text(json.dumps(content), encoding="utf-8")
        path = base / "package" / "skills" / script
        for args in (["build", "spec.json", out], ["read", out]):
            done = subprocess.run(
                ["uv", "run", "--quiet", str(path), *args],
                cwd=work,
                env=env,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=300,
                check=False,
            )
            assert done.returncode == 0, f"{script} {args}: {done.stderr}"
        assert "marker" in done.stdout, done.stdout


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), Model)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            check(Path(tmp).resolve(), server.server_port)
    finally:
        server.shutdown()
    print("office: the model is offered the three skills and their scripts run")


if __name__ == "__main__":
    main()
