#!/usr/bin/env python3
"""/diff, /btw and the HTML skill inside the real Pi: what the model is and is not sent.

A fake model: no network and no cost.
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


def check(base: Path, port: int) -> None:
    agent, work = base / "agent", base / "work"
    agent.mkdir()
    work.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=work, check=True)
    (work / "a.py").write_text("unique_change = 1\n", encoding="utf-8")
    model = {"id": "fake", "contextWindow": 32000, "maxTokens": 2000}
    provider = {"baseUrl": f"http://127.0.0.1:{port}/v1", "api": "openai-completions"}
    providers = {"fake": {**provider, "apiKey": "x", "models": [model]}}
    (agent / "models.json").write_text(json.dumps({"providers": providers}))
    env = {k: v for k, v in os.environ.items() if not k.startswith("PI_")}
    env.update(HOME=str(base), USERPROFILE=str(base), PI_CODING_AGENT_DIR=str(agent))
    env.update(PI_OFFLINE="1")
    install_package(base, env)

    session(env, work, ["/diff"])
    assert REQUESTS == [], "/diff called the model"

    session(env, work, ["first", "/btw aside_question", "second"])
    first, aside, second = REQUESTS
    assert "html-artifact" in first, "the HTML skill is not advertised"
    assert "aside_question" in aside
    assert "first" in aside, "/btw does not see the conversation"
    assert "aside_question" not in second, "the side question entered the conversation"
    assert "unique_change" not in second


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), Model)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            check(Path(tmp).resolve(), server.server_port)
    finally:
        server.shutdown()
    print("comfort: /diff and /btw stay out of the conversation")


if __name__ == "__main__":
    main()
