#!/usr/bin/env python3
"""One real search by the search server, inside the real Pi, once you have said yes.

Run by hand: uv run python tests/live/web_search.py. It sends the query below to DuckDuckGo.
A fake model; uv downloads the pinned server once.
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

DEFINITION = ROOT / "home" / ".chezmoitemplates" / "ddg.json"
QUERY = "Python programming language official site"


def main() -> None:
    model_server = ThreadingHTTPServer(("127.0.0.1", 0), Model)
    threading.Thread(target=model_server.serve_forever, daemon=True).start()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        base = Path(tmp).resolve()
        agent, work = base / "agent", base / "work"
        agent.mkdir()
        work.mkdir()
        server = json.loads(DEFINITION.read_text(encoding="utf-8"))
        (agent / "mcp.json").write_text(json.dumps({"mcpServers": {"ddg": server}}))
        model = {"id": "fake", "contextWindow": 32000, "maxTokens": 2000}
        url = f"http://127.0.0.1:{model_server.server_port}/v1"
        provider = {"baseUrl": url, "api": "openai-completions", "apiKey": "x", "models": [model]}
        (agent / "models.json").write_text(json.dumps({"providers": {"fake": provider}}))
        env = {k: v for k, v in os.environ.items() if not k.startswith(("PI_", "DDG_"))}
        env.update(PI_CODING_AGENT_DIR=str(agent), PI_OFFLINE="1")
        install_package(base, env)
        code = f"text(await tools.mcp__ddg__search({{query:'{QUERY}', max_results:3}}));"
        SCRIPT[:] = [("codemode", {"code": code})]
        output = "\n".join(pi_session(env, work, [True]))
        assert "search results" in output, output[-2000:]
        print(output[-2000:])
    model_server.shutdown()
    print("web search: one question, then results from DuckDuckGo")


if __name__ == "__main__":
    main()
