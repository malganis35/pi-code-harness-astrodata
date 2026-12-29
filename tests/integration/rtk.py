#!/usr/bin/env python3
"""The opt-in rtk rewrite, inside the real Pi: off without the marker, and after the guard.

No network, no model, no cost. `rtk` is a stand-in script whose rewrite creates another file,
so the disk says whether the command was rewritten.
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
from guard import SCRIPT, Model, pi_session  # noqa: E402
from openrouter_privacy import install_package  # noqa: E402

FAKE_RTK = """#!/bin/sh
case "$2" in
"touch asked.txt") echo "touch rewritten.txt" ;;
"touch no.txt") echo "touch slipped.txt" ;;
*) exit 1 ;;
esac
"""


def check(base: Path, port: int) -> None:
    agent, work, tools = base / "agent", base / "work", base / "tools"
    for folder in (agent, work, tools):
        folder.mkdir()
    (tools / "rtk").write_text(FAKE_RTK)
    (tools / "rtk").chmod(0o755)
    model = {"id": "fake", "contextWindow": 32000, "maxTokens": 2000}
    provider = {"baseUrl": f"http://127.0.0.1:{port}/v1", "api": "openai-completions"}
    providers = {"fake": {**provider, "apiKey": "x", "models": [model]}}
    (agent / "models.json").write_text(json.dumps({"providers": providers}))
    (agent / "harness.json").write_text(json.dumps({"permissions": {"deny": ["bash(touch no*)"]}}))
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PI_", "RTK_"))}
    env.update(HOME=str(base), PI_CODING_AGENT_DIR=str(agent), PI_OFFLINE="1")
    env["PATH"] = f"{tools}{os.pathsep}{env['PATH']}"
    install_package(base, env)

    def ran(command: str, **extra: str) -> list[str]:
        for file in work.iterdir():
            file.unlink()
        SCRIPT[:] = [("bash", {"command": command})]
        pi_session({**env, **extra}, work, None)
        return sorted(file.name for file in work.iterdir())

    assert ran("touch asked.txt") == ["asked.txt"], "rewritten without the marker"
    (agent / "rtk-rewrite").touch()
    assert ran("touch asked.txt") == ["rewritten.txt"]
    assert ran("touch asked.txt", RTK_DISABLED="1") == ["asked.txt"]
    assert ran("touch other.txt") == ["other.txt"]
    assert ran("touch no.txt") == [], "the guard did not judge the command as asked"


def main() -> None:
    if sys.platform == "win32":
        print("rtk: skipped on Windows, the stand-in is a shell script")
        return
    server = ThreadingHTTPServer(("127.0.0.1", 0), Model)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            check(Path(tmp).resolve(), server.server_port)
    finally:
        server.shutdown()
    print("rtk: rewrites only when turned on, and after the guard")


if __name__ == "__main__":
    main()
