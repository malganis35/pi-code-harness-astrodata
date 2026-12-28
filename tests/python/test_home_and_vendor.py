"""The chezmoi source, the vendored Pi lockfile and the pins shared by both bootstraps."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AGENT = ROOT / "home" / "private_dot_pi" / "private_agent"
VENDOR = ROOT / "vendor" / "pi"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def pin(script: str, pattern: str) -> str:
    match = re.search(pattern, read(ROOT / script), re.MULTILINE)
    assert match, f"{pattern} not found in {script}"
    return match.group(1)


def test_chezmoi_root_is_home() -> None:
    assert read(ROOT / ".chezmoiroot").strip() == "home"


def test_agent_files_are_private_and_never_overwritten() -> None:
    names = sorted(p.name for p in AGENT.iterdir())
    assert names == [
        "create_private_AGENTS.md",
        "create_private_settings.json",
        "modify_private_mcp.json",
        "modify_private_models.json",
    ]


def test_the_browser_server_is_pinned_isolated_and_hides_dangerous_tools() -> None:
    server = json.loads(read(ROOT / "home" / ".chezmoitemplates" / "playwright.json"))
    package = next(a for a in server["args"] if a.startswith("@playwright/mcp@"))
    assert re.fullmatch(r"@playwright/mcp@\d+\.\d+\.\d+", package), package
    assert "--isolated" in server["args"]
    assert server["toolExposure"] == {
        "browser_run_code_unsafe": "hidden",
        "browser_webmcp_*": "hidden",
    }


def test_the_search_server_is_pinned_and_only_searches() -> None:
    server = json.loads(read(ROOT / "home" / ".chezmoitemplates" / "ddg.json"))
    args = server["args"]
    package = next(a for a in args if a.startswith("duckduckgo-mcp-server"))
    assert re.fullmatch(r"duckduckgo-mcp-server@\d+\.\d+\.\d+", package), package
    # The dependencies are frozen at a date, and links are never shortened into tokens
    # that only the hidden tools could read.
    assert args.index("--exclude-newer") < args.index(package)
    assert args[args.index("--ref-url-threshold") + 1] == "0"
    assert server["toolExposure"] == {"fetch_content": "hidden", "expand_link": "hidden"}


def test_both_bootstraps_pin_the_same_versions() -> None:
    assert pin("bootstrap.sh", r'^PI_VERSION="([^"]+)"') == pin(
        "bootstrap.ps1", r'^\$PiVersion = "([^"]+)"'
    )
    assert pin("bootstrap.sh", r'^CHEZMOI_VERSION="([^"]+)"') == pin(
        "bootstrap.ps1", r'^\$ChezmoiVersion = "([^"]+)"'
    )
    assert pin("bootstrap.sh", r'^REWIND_SOURCE="([^"]+)"') == pin(
        "bootstrap.ps1", r'^\$RewindSource = "([^"]+)"'
    )
    assert pin("bootstrap.sh", r'^ASK_SOURCE="([^"]+)"') == pin(
        "bootstrap.ps1", r'^\$AskSource = "([^"]+)"'
    )
    assert pin("bootstrap.sh", r'^PLAN_SOURCE="([^"]+)"') == pin(
        "bootstrap.ps1", r'^\$PlanSource = "([^"]+)"'
    )


def test_vendored_lockfile_matches_the_pinned_version() -> None:
    version = pin("bootstrap.sh", r'^PI_VERSION="([^"]+)"')
    manifest = json.loads(read(VENDOR / "package.json"))
    assert manifest["dependencies"] == {"@earendil-works/pi-coding-agent": version}
    packages = json.loads(read(VENDOR / "package-lock.json"))["packages"]
    assert packages["node_modules/@earendil-works/pi-coding-agent"]["version"] == version


def test_every_locked_package_has_an_integrity_hash() -> None:
    packages = json.loads(read(VENDOR / "package-lock.json"))["packages"]
    missing = [
        name
        for name, entry in packages.items()
        if name and not entry.get("integrity", "").startswith("sha512-")
    ]
    assert missing == []
    hosts = {entry["resolved"].split("/")[2] for name, entry in packages.items() if name}
    assert hosts == {"registry.npmjs.org"}
