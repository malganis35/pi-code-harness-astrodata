#!/usr/bin/env python3
"""A real page opened by the browser server, inside the real Pi, once you have said yes.

Run by hand: uv run python tests/live/web.py. Needs Google Chrome (a window opens briefly).
A fake model and a page served from this machine; npm downloads the pinned server once.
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

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests" / "integration"))
from guard import SCRIPT, Model, pi_session  # noqa: E402
from openrouter_privacy import install_package  # noqa: E402

DEFINITION = ROOT / "home" / ".chezmoitemplates" / "playwright.json"


class Page(BaseHTTPRequestHandler):
    def log_message(self, *args: object) -> None:
        pass

    def do_GET(self) -> None:
        self.send_response(200)
        self.send_header("content-type", "text/html")
        self.end_headers()
        self.wfile.write(b"<title>t</title><h1>marker-from-the-page</h1>")


def serve(handler: type[BaseHTTPRequestHandler]) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def main() -> None:
    model_server, page = serve(Model), serve(Page)
    npm = shutil.which("npm")
    assert npm, "npm is required"
    cache = subprocess.run(
        [npm, "config", "get", "cache"], capture_output=True, text=True, check=True
    ).stdout.strip()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        base = Path(tmp).resolve()
        agent, work = base / "agent", base / "work"
        agent.mkdir()
        work.mkdir()
        server = json.loads(DEFINITION.read_text(encoding="utf-8"))
        (agent / "mcp.json").write_text(json.dumps({"mcpServers": {"playwright": server}}))
        model = {"id": "fake", "contextWindow": 32000, "maxTokens": 2000}
        url = f"http://127.0.0.1:{model_server.server_port}/v1"
        provider = {"baseUrl": url, "api": "openai-completions", "apiKey": "x", "models": [model]}
        (agent / "models.json").write_text(json.dumps({"providers": {"fake": provider}}))
        env = {k: v for k, v in os.environ.items() if not k.startswith("PI_")}
        env.update(PI_CODING_AGENT_DIR=str(agent), PI_OFFLINE="1", npm_config_cache=cache)
        env.update(HOME=str(base), USERPROFILE=str(base))
        install_package(base, env)
        address = f"http://127.0.0.1:{page.server_port}/"
        code = f"text(await tools.mcp__playwright__browser_navigate({{url:'{address}'}}));"
        code += "text(await tools.mcp__playwright__browser_snapshot({}));"
        SCRIPT[:] = [("codemode", {"code": code})]
        output = "\n".join(pi_session(env, work, [True]))
        assert "marker-from-the-page" in output, output[-2000:]
        print("files written in the project:", sorted(p.name for p in work.iterdir()))
    model_server.shutdown()
    page.shutdown()
    print("web: one question, then the page was read")


if __name__ == "__main__":
    main()
