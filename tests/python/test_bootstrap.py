"""Tests for both bootstraps with fake tools: offline, inside a temporary HOME.

bootstrap.ps1 runs here too when PowerShell is available; its Windows-only branches
are covered by the smoke test on a Windows runner.

The real tools are exercised by tests/smoke/smoke_bootstrap.py.
"""

from __future__ import annotations

import shutil
import stat
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
BASH = shutil.which("bash")
PWSH = shutil.which("pwsh")
PS_OPTIONS = {
    "--help": "-Help",
    "--dry-run": "-DryRun",
    "--pinned-pi": "-PinnedPi",
    "--package": "-Package",
    "--config": "-Config",
}
PIN = "1.12.0"

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="the fake tools are shell scripts")

SYSTEM_TOOLS = (
    "bash",
    "sh",
    "uname",
    "dirname",
    "basename",
    "mkdir",
    "mktemp",
    "mv",
    "cp",
    "rm",
    "chmod",
    "cat",
    "grep",
    "sed",
    "head",
    "cut",
    "tr",
    "ln",
    "ls",
    "readlink",
)

FAKE_PI = """#!/bin/sh
echo "pi $*" >>"$FAKE_LOG"
[ "$1" = "--version" ] && echo "{version}"
exit 0
"""

FAKE_NPM = """#!/bin/sh
echo "npm $*" >>"$FAKE_LOG"
[ -n "$FAKE_NPM_FAIL" ] && exit 1
mkdir -p node_modules/.bin
{
  echo '#!/bin/sh'
  echo 'echo "pi $*" >>"$FAKE_LOG"'
  echo '[ "$1" = "--version" ] && echo {pin}'
  echo 'exit 0'
} >node_modules/.bin/pi
chmod +x node_modules/.bin/pi
"""


def write_exe(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


@dataclass
class Sandbox:
    home: Path
    bin: Path
    log: Path
    shell: str

    def fake(self, name: str, body: str = "") -> None:
        write_exe(self.bin / name, f'#!/bin/sh\necho "{name} $*" >>"$FAKE_LOG"\n{body}\n')

    def run(self, *args: str, **extra: str) -> subprocess.CompletedProcess[str]:
        env = {"HOME": str(self.home), "PATH": str(self.bin), "FAKE_LOG": str(self.log), **extra}
        if self.shell == "ps1":
            assert PWSH is not None
            options = [PS_OPTIONS.get(a, a) for a in args]
            command = [PWSH, "-NoProfile", "-File", str(ROOT / "bootstrap.ps1"), *options]
            env["POWERSHELL_TELEMETRY_OPTOUT"] = "1"
            env["XDG_CACHE_HOME"] = str(self.home.parent / "cache")
        else:
            assert BASH is not None
            command = [BASH, str(ROOT / "bootstrap.sh"), *args]
        return subprocess.run(command, env=env, capture_output=True, text=True, check=False)

    def calls(self) -> str:
        return self.log.read_text() if self.log.exists() else ""

    def files(self) -> list[str]:
        """What the bootstrap left in HOME. PowerShell's own folders are not counted."""
        found = [p.relative_to(self.home) for p in self.home.rglob("*")]
        own = [p for p in found if "powershell" in p.parts]
        ignored = set(own).union(*(p.parents for p in own))
        return sorted(str(p) for p in found if p not in ignored)

    @property
    def launcher(self) -> Path:
        return self.home / ".local" / "bin" / "pi"


@pytest.fixture(params=["sh", "ps1"])
def box(tmp_path: Path, request: pytest.FixtureRequest) -> Sandbox:
    shell: str = request.param
    if shell == "ps1" and PWSH is None:
        pytest.skip("pwsh is not installed")
    sandbox = Sandbox(tmp_path / "home", tmp_path / "bin", tmp_path / "calls.log", shell)
    sandbox.home.mkdir()
    sandbox.bin.mkdir()
    for tool in SYSTEM_TOOLS:
        found = shutil.which(tool)
        if found:
            (sandbox.bin / tool).symlink_to(found)
    sandbox.fake("git")
    sandbox.fake("uv")
    sandbox.fake("chezmoi")
    sandbox.fake("node", "echo 22.19.0")
    write_exe(sandbox.bin / "npm", FAKE_NPM.replace("{pin}", PIN))
    return sandbox


def test_help(box: Sandbox) -> None:
    result = box.run("--help")
    assert result.returncode == 0
    assert "dryrun" in result.stdout.lower().replace("-", "")


def test_unknown_option_is_a_usage_error(box: Sandbox) -> None:
    assert box.run("--nope").returncode == 64


def test_all_missing_prerequisites_are_listed_and_nothing_is_written(box: Sandbox) -> None:
    for tool in ("git", "uv", "node", "npm"):
        (box.bin / tool).unlink()
    result = box.run()
    assert result.returncode == 1
    for name in ("git", "uv", "Node.js"):
        assert name in result.stderr
    assert box.files() == []


@pytest.mark.parametrize("version", ["20.11.1", "22.18.9"])
def test_old_node_is_refused(box: Sandbox, version: str) -> None:
    box.fake("node", f"echo {version}")
    result = box.run()
    assert result.returncode == 1
    assert "22.19" in result.stderr
    assert box.files() == []


def test_dry_run_changes_nothing(box: Sandbox) -> None:
    result = box.run("--dry-run")
    assert result.returncode == 0, result.stderr
    assert PIN in result.stdout
    assert "settings.json" in result.stdout
    assert box.files() == []
    assert "npm ci" not in box.calls()
    assert "chezmoi apply" not in box.calls()
    assert "pi install" not in box.calls()


def test_fresh_install(box: Sandbox) -> None:
    result = box.run()
    assert result.returncode == 0, result.stderr
    calls = box.calls()
    assert "npm ci --ignore-scripts" in calls
    assert f"chezmoi apply --source {ROOT}" in calls
    assert f"pi install {ROOT}" in calls
    assert "pi install npm:pi-rewind@0.5.1" in calls
    assert "pi install npm:@juicesharp/rpiv-ask-user-question@2.16.0" in calls
    assert "pi install npm:@narumitw/pi-plan-mode@0.68.0" in calls
    assert "pi list" in calls
    assert "pi mcp list" in calls
    assert box.launcher.is_file()
    assert "/login" in result.stdout


def test_second_run_does_not_reinstall_pi(box: Sandbox) -> None:
    assert box.run().returncode == 0
    before = box.files()
    box.log.unlink()
    result = box.run()
    assert result.returncode == 0, result.stderr
    assert "npm ci" not in box.calls()
    assert box.files() == before


def test_new_enough_pi_is_kept(box: Sandbox) -> None:
    write_exe(box.bin / "pi", FAKE_PI.replace("{version}", "1.13.0"))
    result = box.run()
    assert result.returncode == 0, result.stderr
    assert "npm ci" not in box.calls()
    assert not box.launcher.exists()
    assert "1.13.0" in result.stderr


def test_pinned_pi_ignores_other_installations(box: Sandbox) -> None:
    write_exe(box.bin / "pi", FAKE_PI.replace("{version}", "1.13.0"))
    result = box.run("--pinned-pi")
    assert result.returncode == 0, result.stderr
    assert "npm ci" in box.calls()


def test_old_pi_is_left_alone_and_reported(box: Sandbox) -> None:
    write_exe(box.bin / "pi", FAKE_PI.replace("{version}", "1.8.0"))
    old = (box.bin / "pi").read_text()
    result = box.run()
    assert result.returncode == 0, result.stderr
    assert "npm ci" in box.calls()
    assert (box.bin / "pi").read_text() == old
    assert "1.8.0" in result.stderr


def test_foreign_file_at_launcher_path_is_not_replaced(box: Sandbox) -> None:
    write_exe(box.launcher, "#!/bin/sh\necho 1.8.0\n")
    result = box.run()
    assert result.returncode == 1
    assert box.launcher.read_text() == "#!/bin/sh\necho 1.8.0\n"
    assert "npm ci" not in box.calls()


def test_new_enough_pi_at_launcher_path_is_kept(box: Sandbox) -> None:
    write_exe(box.launcher, FAKE_PI.replace("{version}", "1.13.0"))
    content = box.launcher.read_text()
    result = box.run(PATH=f"{box.launcher.parent}:{box.bin}")
    assert result.returncode == 0, result.stderr
    assert box.launcher.read_text() == content
    assert "npm ci" not in box.calls()


def test_custom_agent_dir_is_refused(box: Sandbox) -> None:
    result = box.run(PI_CODING_AGENT_DIR=str(box.home / "elsewhere"))
    assert result.returncode == 1
    assert "PI_CODING_AGENT_DIR" in result.stderr
    assert box.files() == []


@pytest.mark.parametrize(
    "source", ["git:github.com/o/r", "https://github.com/o/r", "git:git@github.com:o/r"]
)
def test_unpinned_git_package_is_refused(box: Sandbox, source: str) -> None:
    result = box.run("--package", source)
    assert result.returncode == 64
    assert box.files() == []


def test_pinned_git_package_is_installed(box: Sandbox) -> None:
    source = "git:github.com/o/r@v0.1.0"
    result = box.run("--package", source)
    assert result.returncode == 0, result.stderr
    assert f"pi install {source}" in box.calls()


def test_failed_download_leaves_no_partial_install(box: Sandbox) -> None:
    result = box.run(FAKE_NPM_FAIL="1")
    assert result.returncode != 0
    assert not box.launcher.exists()
    assert not list(box.home.rglob(PIN))
    assert not list(box.home.rglob("staging*"))


def write_config(box: Sandbox, text: str) -> str:
    path = box.home.parent / "picode.config"
    path.write_text(text, newline="")
    return str(path)


def marker(box: Sandbox) -> Path:
    return box.home / ".pi" / "agent" / "rtk-rewrite"


def test_config_values_reach_the_tools(box: Sandbox) -> None:
    box.fake(
        "chezmoi", 'echo "context=$PI_LMSTUDIO_CONTEXT model=$PI_LMSTUDIO_MODEL" >>"$FAKE_LOG"'
    )
    config = write_config(
        box,
        '# mine\r\n\r\nPI_LMSTUDIO_MODEL="qwen/one"\r\nPI_LMSTUDIO_CONTEXT=1000  # loaded\r\n',
    )
    result = box.run("--config", config)
    assert result.returncode == 0, result.stderr
    assert "context=1000 model=qwen/one" in box.calls()


def test_environment_wins_over_config(box: Sandbox) -> None:
    box.fake("chezmoi", 'echo "context=$PI_LMSTUDIO_CONTEXT" >>"$FAKE_LOG"')
    config = write_config(box, "PI_LMSTUDIO_CONTEXT=1000\n")
    result = box.run("--config", config, PI_LMSTUDIO_CONTEXT="2000")
    assert result.returncode == 0, result.stderr
    assert "context=2000" in box.calls()


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("PATH=/tmp\n", "unknown key"),
        ("echo hello\n", "expected KEY=VALUE"),
        ("PI_HARNESS_RTK=1\nPI_HARNESS_RTK=0\n", "set twice"),
        ("PI_HARNESS_RTK=yes\n", "must be 0 or 1"),
    ],
)
def test_bad_config_changes_nothing(box: Sandbox, text: str, message: str) -> None:
    result = box.run("--config", write_config(box, text))
    assert result.returncode == 64, result.stderr
    assert message in result.stderr
    assert box.files() == []


def test_config_is_never_run(box: Sandbox) -> None:
    box.fake("chezmoi", 'echo "model=$PI_LMSTUDIO_MODEL" >>"$FAKE_LOG"')
    result = box.run("--config", write_config(box, "PI_LMSTUDIO_MODEL=$(mkdir ran)\n"))
    assert result.returncode == 0, result.stderr
    assert "model=$(mkdir ran)" in box.calls()


def test_rtk_is_turned_on_and_off(box: Sandbox) -> None:
    box.fake("rtk")
    assert box.run("--config", write_config(box, "PI_HARNESS_RTK=1\n")).returncode == 0
    assert marker(box).exists()
    assert box.run().returncode == 0
    assert marker(box).exists()
    assert box.run(PI_HARNESS_RTK="0").returncode == 0
    assert not marker(box).exists()


def test_rtk_asked_for_but_missing(box: Sandbox) -> None:
    result = box.run(PI_HARNESS_RTK="1")
    assert result.returncode == 1
    assert "rtk" in result.stderr
    assert box.files() == []


def test_dry_run_with_rtk_changes_nothing(box: Sandbox) -> None:
    box.fake("rtk")
    result = box.run("--dry-run", PI_HARNESS_RTK="1")
    assert result.returncode == 0, result.stderr
    assert "would turn rtk rewriting on" in result.stdout
    assert box.files() == []


def test_rtk_init_extension_is_reported(box: Sandbox) -> None:
    box.fake("rtk")
    own = box.home / ".pi" / "agent" / "extensions" / "rtk.ts"
    own.parent.mkdir(parents=True)
    own.write_text("")
    result = box.run(PI_HARNESS_RTK="1")
    assert result.returncode == 0, result.stderr
    assert "before the guard" in result.stderr
    assert own.exists()
