#!/usr/bin/env python3
"""The browser server of the harness, inside the real Pi: it connects, `guard` covers it,
and its dangerous tools are not reachable.

A fake model; no browser is started. npm downloads the pinned server once (cache after that).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests" / "integration"))
from guard import SCRIPT, Model, pi_session  # noqa: E402
from openrouter_privacy import install_package, pi_command  # noqa: E402

DEFINITION = ROOT / "home" / ".chezmoitemplates" / "playwright.json"

CODE = """
const run = async (name, args) => {
  try { await tools[name](args); return 'ran'; } catch (e) { return e.message; }
};
text('navigate: ' + await run('mcp__playwright__browser_navigate', { url: 'http://127.0.0.1:1' }));
text('unsafe: ' + await run('mcp__playwright__browser_run_code_unsafe', { code: '1' }));
text('page tools: ' + await run('mcp__playwright__browser_webmcp_call', { name: 'x' }));
"""


def check(base: Path, port: int) -> None:
    agent, work = base / "agent", base / "work"
    agent.mkdir()
    work.mkdir()
    server = json.loads(DEFINITION.read_text(encoding="utf-8"))
    (agent / "mcp.json").write_text(json.dumps({"mcpServers": {"playwright": server}}))
    model = {"id": "fake", "contextWindow": 32000, "maxTokens": 2000}
    provider = {"baseUrl": f"http://127.0.0.1:{port}/v1", "api": "openai-completions"}
    providers = {"fake": {**provider, "apiKey": "x", "models": [model]}}
    (agent / "models.json").write_text(json.dumps({"providers": providers}))

    npm = shutil.which("npm")
    assert npm, "npm is required"
    cache = subprocess.run(
        [npm, "config", "get", "cache"], capture_output=True, text=True, check=True
    ).stdout.strip()
    env = {k: v for k, v in os.environ.items() if not k.startswith("PI_")}
    env.update(HOME=str(base), USERPROFILE=str(base), PI_CODING_AGENT_DIR=str(agent))
    env.update(npm_config_cache=cache)
    install_package(base, env)

    listing = subprocess.run(
        pi_command("mcp", "list"),
        cwd=work,
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=300,
        check=False,
    )
    assert listing.returncode == 0, listing.stdout + listing.stderr
    assert "playwright: connected" in listing.stdout, listing.stdout

    env.update(PI_OFFLINE="1")
    SCRIPT[:] = [("codemode", {"code": CODE})]
    output = "\n".join(pi_session(env, work, None))
    assert "navigate: guard:" in output, output
    for name in ("browser_run_code_unsafe", "browser_webmcp_call"):
        # The output is JSON: the quotes around the name are escaped.
        assert f'mcp__playwright__{name}\\" is not available' in output, output


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), Model)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            check(Path(tmp).resolve(), server.server_port)
    finally:
        server.shutdown()
    print("web: the browser server connects, guard covers it, dangerous tools are hidden")


if __name__ == "__main__":
    main()
