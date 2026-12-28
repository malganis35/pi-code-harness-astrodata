#!/usr/bin/env python3
"""End-to-end test of the bootstrap with the real tools, inside a temporary HOME.

Runs bootstrap.sh (bootstrap.ps1 on Windows, or with --ps1): a dry run, an install,
then a second run that must change nothing. Needs the network. No model, no key.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests" / "integration"))
import models_merge  # noqa: E402

PI_VERSION = "1.12.0"


def command(powershell: bool, *, dry_run: bool) -> list[str]:
    if powershell:
        shell = shutil.which("pwsh")
        assert shell, "pwsh is required"
        args = [shell, "-NoProfile", "-File", str(ROOT / "bootstrap.ps1"), "-PinnedPi"]
        return [*args, "-DryRun"] if dry_run else args
    shell = shutil.which("bash")
    assert shell, "bash is required"
    args = [shell, str(ROOT / "bootstrap.sh"), "--pinned-pi"]
    return [*args, "--dry-run"] if dry_run else args


def isolated_env(base: Path) -> dict[str, str]:
    home = base / "home"
    home.mkdir()
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("PI_", "XDG_", "OPENROUTER", "npm_", "NPM_"))
    }
    env.update(
        HOME=str(home),
        USERPROFILE=str(home),
        APPDATA=str(base / "appdata"),
        LOCALAPPDATA=str(base / "localappdata"),
        npm_config_cache=str(base / "npm-cache"),
        PI_CODING_AGENT_DIR=str(home / ".pi" / "agent"),
        PI_OFFLINE="1",
    )
    return env


def run(args: list[str], env: dict[str, str]) -> str:
    print(f"$ {' '.join(args)}", flush=True)
    result = subprocess.run(
        args,
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        errors="replace",
        check=False,
        timeout=900,
    )
    print(result.stdout + result.stderr, flush=True)
    assert result.returncode == 0, f"exit {result.returncode}"
    return result.stdout


def snapshot(home: Path) -> dict[str, str]:
    state: dict[str, str] = {}
    for path in sorted(home.rglob("*")):
        key = path.relative_to(home).as_posix()
        if path.is_symlink():
            state[key] = f"link {os.readlink(path)}"
        elif path.is_file():
            state[key] = hashlib.sha256(path.read_bytes()).hexdigest()
        else:
            state[key] = f"dir {stat.S_IMODE(path.stat().st_mode):o}"
    # PowerShell keeps its own cache and module folders in HOME; Windows spells it `PowerShell`.
    own = [PurePosixPath(k) for k in state if "powershell" in k.lower().split("/")]
    ignored = {p.as_posix() for p in own} | {q.as_posix() for p in own for q in p.parents}
    return {key: value for key, value in state.items() if key not in ignored}


def installed_state(base: Path) -> dict[str, str]:
    """HOME, plus the Windows data folder, which is outside it."""
    state = snapshot(base / "home")
    data = base / "localappdata" / "pi-code-harness"
    if data.exists():
        state.update({f"localappdata/{k}": v for k, v in snapshot(data).items()})
    return state


def differences(before: dict[str, str], after: dict[str, str]) -> list[str]:
    return sorted(k for k in before.keys() | after.keys() if before.get(k) != after.get(k))


def installed_pi(home: Path) -> list[str]:
    if os.name == "nt":
        return ["cmd", "/c", str(home / ".local" / "bin" / "pi.cmd")]
    return [str(home / ".local" / "bin" / "pi")]


def find_chezmoi(base: Path) -> str:
    """The chezmoi on PATH, or the one the bootstrap just downloaded."""
    found = shutil.which("chezmoi")
    if found:
        return found
    name = "chezmoi.exe" if os.name == "nt" else "chezmoi"
    return str(next(base.rglob(f"chezmoi-*/{name}")))


def main(argv: list[str]) -> int:
    powershell = os.name == "nt" or "--ps1" in argv
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        base = Path(tmp).resolve()
        env = isolated_env(base)
        home = base / "home"
        agent = home / ".pi" / "agent"

        run(command(powershell, dry_run=True), env)
        left = installed_state(base)
        assert left == {}, f"dry run wrote files: {list(left)[:10]}"

        run(command(powershell, dry_run=False), env)
        assert run([*installed_pi(home), "--version"], env).strip() == PI_VERSION
        settings = json.loads((agent / "settings.json").read_text(encoding="utf-8"))
        assert len(settings["packages"]) == 4, settings
        assert "npm:pi-rewind@0.5.1" in settings["packages"], settings
        assert "npm:@juicesharp/rpiv-ask-user-question@2.16.0" in settings["packages"], settings
        assert "npm:@narumitw/pi-plan-mode@0.68.0" in settings["packages"], settings
        for name in ("models.json", "mcp.json", "AGENTS.md"):
            assert (agent / name).is_file(), f"{name} missing"
        servers = json.loads((agent / "mcp.json").read_text(encoding="utf-8"))["mcpServers"]
        assert sorted(servers) == ["ddg", "playwright"], servers
        listed = run([*installed_pi(home), "mcp", "list"], env)
        assert "playwright: connected" in listed, listed
        assert "ddg: connected" in listed, listed

        # A personal edit must survive the second run.
        with (agent / "AGENTS.md").open("a", encoding="utf-8") as handle:
            handle.write("\nMy own note.\n")
        before = installed_state(base)
        run(command(powershell, dry_run=False), env)
        changed = differences(before, installed_state(base))
        assert changed == [], f"second run changed: {changed[:20]}"
        models_merge.main(find_chezmoi(base))
    print("smoke: bootstrap OK (dry run wrote nothing, second run changed nothing)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
