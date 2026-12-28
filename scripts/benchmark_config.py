"""The configurations the benchmark compares, each in temporary folders.

`bare` is Pi with a models.json and nothing else. `harness` adds what the bootstrap installs that
acts without a user: a copy of this package, the pinned third-party packages and the global
instructions. The MCP servers (browser, web search) are left out. Your own Pi configuration is
neither read nor written.

The two other configurations are `harness` with one part changed, to measure `verify`:
`harness-no-verify` turns it off, `harness-all-rules` gives it ruff's default rules back.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIGS = ("bare", "harness", "harness-no-verify", "harness-all-rules")
# Only what Pi loads: the task solutions must not be reachable through the package.
PACKAGE_FOLDERS = ("extensions", "prompts", "skills")
INSTRUCTIONS = "home/private_dot_pi/private_agent/create_private_AGENTS.md"
PINNED = re.compile(r'^\w+_SOURCE="(npm:[^"]+)"$', re.MULTILINE)


@dataclass(frozen=True)
class Limits:
    context_window: int = 32768
    max_tokens: int = 8000


def models_json(model: str, limits: Limits) -> dict[str, object]:
    """The provider settings of one model, the same for every configuration."""
    provider, _, name = model.partition("/")
    if provider == "lmstudio":
        url = os.environ.get("PI_LMSTUDIO_BASE_URL", "http://127.0.0.1:1234/v1")
        entry = {"id": name, "contextWindow": limits.context_window, "maxTokens": limits.max_tokens}
        settings: dict[str, object] = {
            "baseUrl": url,
            "api": "openai-completions",
            "apiKey": "local",
            "models": [entry],
        }
    elif provider == "openrouter":
        collection = os.environ.get("PI_OPENROUTER_DATA_COLLECTION", "deny")
        settings = {
            "compat": {"openRouterRouting": {"data_collection": collection}},
            "modelOverrides": {name: {"maxTokens": limits.max_tokens}},
        }
    else:
        raise ValueError(f"no settings for provider {provider!r}: use lmstudio/ or openrouter/")
    return {"providers": {provider: settings}}


def pinned_packages(bootstrap: Path = ROOT / "bootstrap.sh") -> list[str]:
    return PINNED.findall(bootstrap.read_text(encoding="utf-8"))


def uv_folder(*args: str) -> str:
    done = subprocess.run(  # noqa: S603 - fixed arguments
        ["uv", *args],  # noqa: S607
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    return done.stdout.strip()


def environment(home: Path, agent_dir: Path) -> dict[str, str]:
    """A temporary HOME for Pi; the uv downloads stay shared, so that they are not timed."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("PI_")}
    env.pop("VIRTUAL_ENV", None)
    env.pop("XDG_CONFIG_HOME", None)  # your own ruff or uv settings would change the runs
    env["UV_CACHE_DIR"] = uv_folder("cache", "dir")
    env["UV_PYTHON_INSTALL_DIR"] = uv_folder("python", "dir")
    env.update(HOME=str(home), USERPROFILE=str(home), PI_CODING_AGENT_DIR=str(agent_dir))
    return env


def build_template(config: str, root: Path, pi: list[str], model: str, limits: Limits) -> Path:
    """Prepare the agent folder of a configuration once; each run works on a copy of it."""
    agent_dir = root / config / "template"
    home = root / config / "home"
    agent_dir.mkdir(parents=True)
    home.mkdir()
    settings = json.dumps(models_json(model, limits), indent=2)
    (agent_dir / "models.json").write_text(settings, encoding="utf-8")
    if config == "bare":
        return agent_dir
    package = root / config / "package"
    for folder in PACKAGE_FOLDERS:
        shutil.copytree(ROOT / folder, package / folder)
    shutil.copy(ROOT / "package.json", package)
    shutil.copy(ROOT / INSTRUCTIONS, agent_dir / "AGENTS.md")
    env = environment(home, agent_dir)
    for source in (str(package), *pinned_packages()):
        subprocess.run(  # noqa: S603 - the same installs as the bootstrap
            [*pi, "install", source], env=env, stdin=subprocess.DEVNULL, check=True, timeout=600
        )
    return agent_dir


def run_environment(template: Path, number: int) -> dict[str, str]:
    """Fresh HOME and agent folder for one run, at the same depth as the template."""
    base = template.parent
    agent_dir, home = base / f"agent-{number}", base / f"home-{number}"
    shutil.copytree(template, agent_dir, symlinks=True)
    home.mkdir()
    env = environment(home, agent_dir)
    env["PI_OFFLINE"] = "1"
    if base.name == "harness-no-verify":
        env["PI_VERIFY"] = "0"
    if base.name == "harness-all-rules":
        # An empty user configuration: ruff keeps its defaults, and verify follows it as written.
        settings = home / ".config" / "ruff" / "ruff.toml"
        settings.parent.mkdir(parents=True)
        settings.touch()
    return env


def warm_cache(task_folders: list[Path], work: Path) -> None:
    """Download the tools of the Python tasks before the first timed run."""
    for number, folder in enumerate(task_folders):
        if not (folder / "files" / "pyproject.toml").is_file():
            continue
        project = work / f"warm-{number}"
        shutil.copytree(folder / "files", project)
        env = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"}
        for command in (["uv", "sync"], ["uvx", "ruff@0.17.8", "--version"]):
            subprocess.run(  # noqa: S603 - fixed commands
                command, cwd=project, env=env, capture_output=True, check=True, timeout=600
            )
