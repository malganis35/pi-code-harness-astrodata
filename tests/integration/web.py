#!/usr/bin/env python3
"""The web servers of the harness (browser, search), inside the real Pi: they connect, `guard`
covers them, and the tools the harness hides are not reachable.

A fake model; no browser is started and no search is sent. npm and uv download the pinned
servers once (cache after that).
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

TEMPLATES = ROOT / "home" / ".chezmoitemplates"

CODE = """
const run = async (name, args) => {
  try { await tools[name](args); return 'ran'; } catch (e) { return e.message; }
};
text('navigate: ' + await run('mcp__playwright__browser_navigate', { url: 'http://127.0.0.1:1' }));
text('unsafe: ' + await run('mcp__playwright__browser_run_code_unsafe', { code: '1' }));
text('page tools: ' + await run('mcp__playwright__browser_webmcp_call', { name: 'x' }));
text('search: ' + await run('mcp__ddg__search', { query: 'never sent' }));
text('page: ' + await run('mcp__ddg__fetch_content', { url: 'http://127.0.0.1:1' }));
text('link: ' + await run('mcp__ddg__expand_link', { token: 'ref://00000000' }));
"""


def check(base: Path, port: int) -> None:
    agent, work = base / "agent", base / "work"
    agent.mkdir()
    work.mkdir()
    servers = {
        name: json.loads((TEMPLATES / f"{name}.json").read_text(encoding="utf-8"))
        for name in ("playwright", "ddg")
    }
    (agent / "mcp.json").write_text(json.dumps({"mcpServers": servers}))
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
    # uv keeps its cache and its Python under the home folder, which is a temporary one here.
    uv = shutil.which("uv")
    assert uv, "uv is required"
    for variable, command in (("UV_CACHE_DIR", "cache"), ("UV_PYTHON_INSTALL_DIR", "python")):
        found = subprocess.run([uv, command, "dir"], capture_output=True, text=True, check=True)
        env[variable] = found.stdout.strip()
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
    assert "ddg: connected" in listing.stdout, listing.stdout

    env.update(PI_OFFLINE="1")
    SCRIPT[:] = [("codemode", {"code": CODE})]
    output = "\n".join(pi_session(env, work, None))
    assert "navigate: guard:" in output, output
    # The search declares nothing about itself: `guard` asks, so without an interface it stops.
    assert "search: guard:" in output, output
    hidden = (
        "playwright__browser_run_code_unsafe",
        "playwright__browser_webmcp_call",
        "ddg__fetch_content",
        "ddg__expand_link",
    )
    for name in hidden:
        # The output is JSON: the quotes around the name are escaped.
        assert f'mcp__{name}\\" is not available' in output, output


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), Model)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            check(Path(tmp).resolve(), server.server_port)
    finally:
        server.shutdown()
    print("web: both servers connect, guard covers them, the tools we hide are not reachable")


if __name__ == "__main__":
    main()
