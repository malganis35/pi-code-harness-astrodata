#!/usr/bin/env python3
"""Report what is installed on this machine for Pi, and what looks wrong.

    doctor.py                          print the report; change nothing
    doctor.py --write-config [FILE]    also write the settings of this machine to FILE
                                       (default: ~/.dotfiles/.picode.config), for
                                       `bootstrap.sh --config FILE` elsewhere
    --force                            replace FILE if it exists

A key is reported as present or absent; its value is never printed or written, and
`auth.json` is never opened. The only network request goes to LM Studio on this machine.

Marks: fine, absent but optional, worth a look (Pi works), needs you.
The exit code is 1 when something needs you.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Any

LM_STUDIO_URL = "http://localhost:1234"
DEFAULT_CONFIG = "~/.dotfiles/.picode.config"
TOOLS = ("pi", "node", "uv", "git", "chezmoi", "rtk")
REQUIRED = ("pi", "node", "uv", "git")
SETTINGS = (
    "PI_LMSTUDIO_MODEL",
    "PI_LMSTUDIO_CONTEXT",
    "PI_LMSTUDIO_BASE_URL",
    "PI_LMSTUDIO_REMOTE_MODEL",
    "PI_LMSTUDIO_REMOTE_CONTEXT",
    "PI_LMSTUDIO_REMOTE_BASE_URL",
    "PI_OPENROUTER_DATA_COLLECTION",
    "PI_HARNESS_RTK",
    "PI_HARNESS_DATA_DIR",
    "PI_HARNESS_BIN_DIR",
    "PI_HARNESS_DEV",
    "PI_CODING_AGENT_DIR",
    "PI_OFFLINE",
    "RTK_DISABLED",
)
KEYS = ("OPENROUTER_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_API_KEY")
OK, NONE, WARN, ERROR = "ok", "none", "warn", "error"
ICONS = {OK: "\u2705", NONE: "\u2796", WARN: "\u26a0\ufe0f ", ERROR: "\u274c"}
TEXT_MARKS = {OK: "[OK]", NONE: "[-] ", WARN: "[!] ", ERROR: "[X] "}


def agent_dir() -> Path:
    return Path(os.environ.get("PI_CODING_AGENT_DIR") or Path.home() / ".pi" / "agent")


def read_json(path: Path, problems: list[str]) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        problems.append(f"{path.name} cannot be read as JSON")
        return {}
    return data if isinstance(data, dict) else {}


def without_credentials(url: str) -> str:
    """A URL or package source without its user, password, query and fragment."""
    if "//" not in url:
        return url
    return re.sub(r"//[^/?#\s]*@", "//", url).split("?")[0].split("#")[0]


def version_of(name: str) -> str | None:
    """First line of `<name> --version`, "?" when it says nothing, None when not found."""
    found = shutil.which(name)
    if not found:
        return None
    try:
        result = subprocess.run(  # noqa: S603
            [found, "--version"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=30,
            env={**os.environ, "PI_OFFLINE": "1"},
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return "?"
    lines = (result.stdout or result.stderr).strip().splitlines()
    return lines[0] if lines else "?"


def harness_chezmoi() -> str | None:
    """The chezmoi the bootstrap downloaded for itself, which is not on PATH."""
    data = os.environ.get("PI_HARNESS_DATA_DIR")
    if not data:
        if os.name == "nt":
            base = os.environ.get("LOCALAPPDATA")
        else:
            base = os.environ.get("XDG_DATA_HOME")
        data = str(Path(base or Path.home() / ".local" / "share") / "pi-code-harness")
    name = "chezmoi.exe" if os.name == "nt" else "chezmoi"
    found = sorted(Path(data, "tools").glob(f"chezmoi-*/{name}"))
    return str(found[-1]) if found else None


def tool_versions() -> dict[str, str | None]:
    tools = {name: version_of(name) for name in TOOLS}
    own = harness_chezmoi()
    if not tools["chezmoi"] and own:
        tools["chezmoi"] = version_of(own)
    return tools


def loaded_models(url: str = LM_STUDIO_URL) -> dict[str, int] | None:
    """Loaded LM Studio models and their context length; None when it does not answer."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(f"{url}/api/v0/models", timeout=3) as response:
            data = json.load(response)["data"]
        return {
            m["id"]: int(m.get("loaded_context_length") or 0)
            for m in data
            if m.get("state") == "loaded"
        }
    except (OSError, ValueError, KeyError, TypeError):
        return None


def inspect() -> dict[str, Any]:
    agent = agent_dir()
    problems: list[str] = []
    settings = read_json(agent / "settings.json", problems)
    models = read_json(agent / "models.json", problems)
    mcp = read_json(agent / "mcp.json", problems)
    packages = [
        without_credentials(p if isinstance(p, str) else str(p.get("source", "?")))
        for p in settings.get("packages", [])
    ]
    extensions = agent / "extensions"
    return {
        "tools": tool_versions(),
        "packages": packages,
        "extensions": sorted(p.name for p in extensions.iterdir()) if extensions.is_dir() else [],
        "mcp": sorted(mcp.get("mcpServers", {})),
        "providers": models.get("providers", {}),
        "rtk_marker": (agent / "rtk-rewrite").is_file(),
        "stored_logins": (agent / "auth.json").is_file(),
        "settings": {n: os.environ[n] for n in SETTINGS if n in os.environ},
        "keys": {n: bool(os.environ.get(n)) for n in KEYS},
        "loaded": loaded_models(),
        "problems": problems,
    }


def has_harness(packages: list[str]) -> bool:
    return any("pi-code-harness" in p for p in packages)


def alerts(state: dict[str, Any]) -> list[tuple[str, str]]:
    found = [(ERROR, problem) for problem in state["problems"]]
    found += [(ERROR, f"{n} is not installed") for n in REQUIRED if not state["tools"][n]]
    harness = has_harness(state["packages"])
    if not harness:
        found.append((ERROR, "the harness is not installed: run ./bootstrap.sh from its folder"))
    own_rtk = "rtk.ts" in state["extensions"]
    if own_rtk and harness:
        text = "extensions/rtk.ts rewrites commands before the guard sees them: delete it"
        found.append((ERROR, text))
    if state["rtk_marker"] and not harness:
        text = "rtk rewriting is asked for, but the harness that does it is not installed"
        found.append((WARN, text))
    if state["rtk_marker"] and not state["tools"]["rtk"]:
        found.append((ERROR, "rtk rewriting is on, but rtk is not installed"))
    if state["tools"]["rtk"] and not own_rtk and not state["rtk_marker"]:
        text = "rtk is installed but Pi does not use it (PI_HARNESS_RTK=1 turns it on)"
        found.append((WARN, text))
    declared = state["providers"].get("lmstudio", {}).get("models", [])
    if declared and state["loaded"] is None:
        found.append((WARN, "LM Studio is not answering: its models cannot be used now"))
    for model in declared:
        loaded = (state["loaded"] or {}).get(model.get("id"))
        window = model.get("contextWindow")
        if loaded and window and window > loaded:
            text = (
                f"{model['id']}: Pi counts on {window} tokens but LM Studio loaded {loaded}: "
                "compaction will come too late"
            )
            found.append((ERROR, text))
        elif loaded and window and window < loaded:
            found.append((WARN, f"{model['id']}: Pi uses {window} of the {loaded} tokens loaded"))
    return found


def marks_for(encoding: str | None) -> dict[str, str]:
    """Icons, or plain text where the terminal cannot write them."""
    try:
        "".join(ICONS.values()).encode(encoding or "ascii")
    except (UnicodeEncodeError, LookupError):
        return TEXT_MARKS
    return ICONS


def tool_line(state: dict[str, Any], name: str, marks: dict[str, str]) -> str:
    version = state["tools"][name]
    if version:
        return f"  {marks[OK]} {name:8} {version}"
    if name in REQUIRED or (name == "rtk" and state["rtk_marker"]):
        return f"  {marks[ERROR]} {name:8} not found"
    why = "the installer downloads it" if name == "chezmoi" else "optional"
    return f"  {marks[NONE]} {name:8} not found ({why})"


def summary(found: list[tuple[str, str]]) -> str:
    errors = sum(level == ERROR for level, _ in found)
    warnings = sum(level == WARN for level, _ in found)
    return (
        f"Summary: {errors} action{'s' * (errors != 1)} needed, "
        f"{warnings} warning{'s' * (warnings != 1)}"
    )


def report(state: dict[str, Any], marks: dict[str, str] = ICONS) -> str:
    legend = (
        (OK, "fine"),
        (NONE, "absent, optional"),
        (WARN, "worth a look"),
        (ERROR, "needs you"),
    )
    lines = ["   ".join(f"{marks[level]} {text}" for level, text in legend), "", "Tools"]
    lines += [tool_line(state, name, marks) for name in state["tools"]]
    for title, names in (
        ("Pi packages", state["packages"]),
        ("Pi extensions of your own", state["extensions"]),
        ("MCP servers", state["mcp"]),
    ):
        lines += ["", title] + [f"  {n}" for n in names or ["none"]]
    lines += ["", "Models declared in Pi"]
    for name, provider in state["providers"].items():
        url = provider.get("baseUrl")
        lines.append(f"  {name}" + (f"  {without_credentials(url)}" if url else ""))
        lines += [
            f"    {m.get('id')}  context {m.get('contextWindow', '?')}, "
            f"reply {m.get('maxTokens', '?')}"
            for m in provider.get("models", [])
        ]
    if not state["providers"]:
        lines.append("  none")
    lines += ["", "LM Studio on this machine"]
    if state["loaded"] is None:
        lines.append("  not answering")
    else:
        lines += [f"  {i}  loaded with {c}" for i, c in state["loaded"].items()] or [
            "  no model loaded"
        ]
    lines += ["", "Environment"]
    for name, value in state["settings"].items():
        lines.append(f"  {name}={without_credentials(value)}")
    if not state["settings"]:
        lines.append("  no harness setting is set")
    presence = {**state["keys"], "logins stored by Pi": state["stored_logins"]}
    lines += [
        f"  {marks[OK]} {name}: present" if there else f"  {name}: absent"
        for name, there in presence.items()
    ]
    found = alerts(state)
    lines += ["", "To look at"]
    # What needs the user comes first.
    lines += [f"  {marks[level]} {text}" for level, text in sorted(found, key=lambda a: a[0])] or [
        f"  {marks[OK]} nothing"
    ]
    lines += ["", summary(found)]
    return "\n".join(lines)


def config_value(value: object) -> str | None:
    """The value as `--config` reads it back, or None when it cannot be written."""
    text = str(value)
    if not text or any(c in text for c in "\r\n\"'"):
        return None
    return f'"{text}"' if "#" in text or text != text.strip() or " " in text else text


def config_text(state: dict[str, Any]) -> str:
    lines = [
        "# Settings of one machine, for: ./bootstrap.sh --config <this file>",
        "# Written by scripts/doctor.py. Read as text, never run. No key belongs here.",
    ]

    def add(key: str, value: object) -> None:
        text = config_value(value)
        if text is not None:
            lines.append(f"{key}={text}")

    for name, prefix in (("lmstudio", "PI_LMSTUDIO"), ("lmstudio-remote", "PI_LMSTUDIO_REMOTE")):
        provider = state["providers"].get(name, {})
        models = [m for m in provider.get("models", []) if m.get("id") and m.get("contextWindow")]
        if not models:
            continue
        # The model LM Studio has loaded, else the first one declared.
        loaded = (state["loaded"] or {}) if name == "lmstudio" else {}
        chosen = next((m for m in models if m["id"] in loaded), models[0])
        add(f"{prefix}_MODEL", chosen["id"])
        add(f"{prefix}_CONTEXT", chosen["contextWindow"])
        url = without_credentials(provider.get("baseUrl", ""))
        if url and url != f"{LM_STUDIO_URL}/v1":
            add(f"{prefix}_BASE_URL", url)
    routing = state["providers"].get("openrouter", {}).get("compat", {})
    collection = routing.get("openRouterRouting", {}).get("data_collection")
    if collection in ("allow", "deny"):
        add("PI_OPENROUTER_DATA_COLLECTION", collection)
    if state["rtk_marker"] or "rtk.ts" in state["extensions"]:
        add("PI_HARNESS_RTK", 1)
    else:
        lines.append("# PI_HARNESS_RTK=1")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    parser.add_argument("--write-config", nargs="?", const=DEFAULT_CONFIG, metavar="FILE")
    parser.add_argument("--force", action="store_true", help="replace FILE if it exists")
    args = parser.parse_args(argv)
    state = inspect()
    print(report(state, marks_for(sys.stdout.encoding)))
    code = int(any(level == ERROR for level, _ in alerts(state)))
    if args.write_config is None:
        return code
    path = Path(args.write_config).expanduser()
    if path.exists() and not args.force:
        print(f"error: {path} exists; use --force to replace it", file=sys.stderr)
        return 1
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(config_text(state), encoding="utf-8", newline="\n")
    print(f"\nwritten: {path}")
    return code


if __name__ == "__main__":
    sys.exit(main())
