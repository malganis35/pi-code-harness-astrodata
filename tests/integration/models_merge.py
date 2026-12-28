#!/usr/bin/env python3
"""The models.json merge, run by the real chezmoi on temporary folders.

Also checks that Pi accepts the result and lists both providers. Needs chezmoi: either
on PATH, or the one the bootstrap smoke test can download (see --chezmoi).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
PI_JS = ROOT / "node_modules" / "@earendil-works" / "pi-coding-agent" / "dist" / "cli.js"
MODEL = "vendor/some-model"


def apply(chezmoi: str, home: Path, **variables: str) -> subprocess.CompletedProcess[str]:
    # A fresh state for every run, as the bootstrap does.
    scratch = Path(tempfile.mkdtemp(dir=home.parent))
    (scratch / "config.toml").touch()
    env = {k: v for k, v in os.environ.items() if not k.startswith("PI_")}
    env.update(HOME=str(home), USERPROFILE=str(home), **variables)
    args = [chezmoi, "apply", "--source", str(ROOT), "--destination", str(home)]
    args += ["--config", str(scratch / "config.toml"), "--cache", str(scratch / "cache")]
    args += ["--persistent-state", str(scratch / "state.boltdb"), "--no-tty"]
    return subprocess.run(
        args, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False
    )


def ok(chezmoi: str, home: Path, **variables: str) -> dict[str, Any]:
    result = apply(chezmoi, home, **variables)
    assert result.returncode == 0, result.stderr
    text = (home / ".pi" / "agent" / "models.json").read_text(encoding="utf-8")
    document: dict[str, Any] = json.loads(text) if not text.startswith("//") else {}
    return document


def check_mcp(chezmoi: str, home: Path) -> None:
    """The servers of the harness are added to mcp.json, and yours are never replaced."""
    mcp = home / ".pi" / "agent" / "mcp.json"
    templates = ROOT / "home" / ".chezmoitemplates"
    ours = {
        name: json.loads((templates / f"{name}.json").read_text(encoding="utf-8"))
        for name in ("playwright", "ddg")
    }
    mcp.parent.mkdir(parents=True)

    mcp.write_text('{"mcpServers":{"mine":{"command":"x"}}}', encoding="utf-8")
    ok(chezmoi, home)
    servers = json.loads(mcp.read_text(encoding="utf-8"))["mcpServers"]
    assert servers == {"mine": {"command": "x"}, **ours}, servers

    # One of the two already there, under your own settings: only the other is added.
    for kept, added in (("playwright", "ddg"), ("ddg", "playwright")):
        mcp.write_text(json.dumps({"mcpServers": {kept: {"enabled": False}}}), encoding="utf-8")
        ok(chezmoi, home)
        servers = json.loads(mcp.read_text(encoding="utf-8"))["mcpServers"]
        assert servers == {kept: {"enabled": False}, added: ours[added]}, servers

    off = '// mine\n{"mcpServers":{"playwright":{"enabled":false},"ddg":{"command":"mine"}}}\n'
    mcp.write_text(off, encoding="utf-8", newline="\n")
    ok(chezmoi, home)
    assert mcp.read_text(encoding="utf-8") == off
    mcp.unlink()


def check(chezmoi: str, base: Path) -> None:
    home = base / "home"
    home.mkdir()
    models = home / ".pi" / "agent" / "models.json"
    openrouter = {"compat": {"openRouterRouting": {"data_collection": "deny"}}}

    # Permissions of files you already have are not loosened.
    if os.name != "nt":
        models.parent.mkdir(parents=True)
        names = ("settings.json", "mcp.json", "AGENTS.md", "models.json")
        for name in names:
            (models.parent / name).write_text("{}", encoding="utf-8")
            (models.parent / name).chmod(0o600)
        ok(chezmoi, home)
        modes = {name: (models.parent / name).stat().st_mode & 0o777 for name in names}
        assert modes == dict.fromkeys(names, 0o600), modes
        for name in names:
            (models.parent / name).unlink()

    # Its own empty home: nothing may have created the folder before, on any system.
    check_mcp(chezmoi, base / "mcp-home")

    # A new machine, nothing configured for LM Studio.
    assert ok(chezmoi, home) == {"providers": {"openrouter": openrouter}}

    # Collection is allowed only on request, the choice then stays, and it can be taken back.
    routing = ("providers", "openrouter", "compat", "openRouterRouting", "data_collection")

    def choice(document: dict[str, Any]) -> Any:
        value: Any = document
        for key in routing:
            value = value[key]
        return value

    assert choice(ok(chezmoi, home, PI_OPENROUTER_DATA_COLLECTION="allow")) == "allow"
    assert choice(ok(chezmoi, home)) == "allow"
    assert choice(ok(chezmoi, home, PI_OPENROUTER_DATA_COLLECTION="deny")) == "deny"
    kept = models.read_bytes()
    assert apply(chezmoi, home, PI_OPENROUTER_DATA_COLLECTION="yes").returncode != 0
    assert models.read_bytes() == kept

    # An LM Studio model is added from the environment.
    variables = {"PI_LMSTUDIO_MODEL": MODEL, "PI_LMSTUDIO_CONTEXT": "32768"}
    local = ok(chezmoi, home, **variables)["providers"]["lmstudio"]
    assert local["baseUrl"] == "http://localhost:1234/v1"
    assert local["models"] == [{"id": MODEL, "contextWindow": 32768, "maxTokens": 8192}]

    # Same input, then no input: the file does not change.
    before = models.read_bytes()
    ok(chezmoi, home, **variables)
    ok(chezmoi, home)
    assert models.read_bytes() == before

    # A WSL address replaces the default, only when passed.
    wsl = ok(chezmoi, home, PI_LMSTUDIO_BASE_URL="http://192.0.2.1:1234/v1")
    assert wsl["providers"]["lmstudio"]["baseUrl"] == "http://192.0.2.1:1234/v1"
    assert ok(chezmoi, home) == wsl

    # A second server on another machine sits next to the local one.
    remote = {"PI_LMSTUDIO_REMOTE_MODEL": MODEL, "PI_LMSTUDIO_REMOTE_CONTEXT": "65536"}
    assert apply(chezmoi, home, **remote).returncode != 0  # no address yet
    remote["PI_LMSTUDIO_REMOTE_BASE_URL"] = "http://192.0.2.2:1234/v1"
    both = ok(chezmoi, home, **remote)["providers"]
    assert both["lmstudio"] == wsl["providers"]["lmstudio"]
    assert both["lmstudio-remote"] == {
        "baseUrl": "http://192.0.2.2:1234/v1",
        "api": "openai-completions",
        "apiKey": "lm-studio",
        "models": [{"id": MODEL, "contextWindow": 65536, "maxTokens": 16384}],
    }
    assert ok(chezmoi, home)["providers"] == both

    # Pi accepts the file and lists every provider.
    node = shutil.which("node")
    assert node, "node is required"
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PI_", "OPENROUTER"))}
    env.update(HOME=str(home), USERPROFILE=str(home), PI_OFFLINE="1")
    env.update(PI_CODING_AGENT_DIR=str(models.parent), OPENROUTER_API_KEY="fake-not-a-key")
    listed = subprocess.run(
        [node, str(PI_JS), "--list-models"],
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        check=True,
    )
    providers = {line.split()[0] for line in listed.stdout.splitlines() if line.strip()}
    assert {"lmstudio", "lmstudio-remote", "openrouter"} <= providers, providers

    # Choices already in the file are kept, and an unchanged file keeps its comments.
    mine = '// mine\n{"providers":{"openrouter":{"compat":{"openRouterRouting":'
    mine += '{"data_collection":"allow"}}}}}\n'
    models.write_text(mine, encoding="utf-8", newline="\n")
    ok(chezmoi, home)
    assert models.read_text(encoding="utf-8") == mine

    # Other providers survive a merge that has something to add.
    models.write_text('{"providers":{"other":{"baseUrl":"u"}}}', encoding="utf-8")
    merged = ok(chezmoi, home)["providers"]
    assert merged == {"other": {"baseUrl": "u"}, "openrouter": openrouter}

    # A missing context length or a broken file stops with an error and changes nothing.
    before = models.read_bytes()
    assert apply(chezmoi, home, PI_LMSTUDIO_MODEL=MODEL).returncode != 0
    models.write_text("{broken", encoding="utf-8")
    assert apply(chezmoi, home).returncode != 0
    assert models.read_text(encoding="utf-8") == "{broken"
    models.write_bytes(before)


def main(chezmoi: str | None = None) -> None:
    chezmoi = chezmoi or shutil.which("chezmoi")
    assert chezmoi, "chezmoi is required"
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        check(chezmoi, Path(tmp).resolve())
    print("config: merges OK, Pi lists lmstudio and openrouter")


if __name__ == "__main__":
    main()
