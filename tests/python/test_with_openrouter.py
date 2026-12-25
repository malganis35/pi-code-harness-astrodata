"""Tests for scripts/with-openrouter.sh: the key reaches the child and is never printed."""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "with-openrouter.sh"
BASH = shutil.which("bash")
PLACEHOLDER = "placeholder-value-for-tests"

pytestmark = pytest.mark.skipif(BASH is None, reason="bash is required")


def run(
    args: list[str], env: dict[str, str], path: str | None = None
) -> subprocess.CompletedProcess[str]:
    assert BASH is not None
    full_env = {"PATH": path if path is not None else os.environ["PATH"], **env}
    return subprocess.run(
        [BASH, str(SCRIPT), *args], env=full_env, capture_output=True, text=True, check=False
    )


def fake_bin(tmp_path: Path, name: str, body: str) -> Path:
    directory = tmp_path / "bin"
    directory.mkdir(exist_ok=True)
    exe = directory / name
    exe.write_text(f"#!/bin/sh\n{body}\n")
    exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
    return directory


CHILD_SCRIPT = '[ "$OPENROUTER_API_KEY" = "' + PLACEHOLDER + '" ] && echo CHILD_GOT_KEY'
CHECK_CHILD = ["bash", "-c", CHILD_SCRIPT]


def test_no_command_is_a_usage_error() -> None:
    result = run([], {})
    assert result.returncode == 64
    assert "usage" in result.stderr.lower()


def test_custom_key_command_reaches_child_and_is_not_printed() -> None:
    result = run(CHECK_CHILD, {"PI_KEY_COMMAND": f"printf %s {PLACEHOLDER}"})
    assert result.returncode == 0
    assert result.stdout.strip() == "CHILD_GOT_KEY"
    assert PLACEHOLDER not in result.stdout + result.stderr


def test_keychain_lookup_is_used_with_the_service_name(tmp_path: Path) -> None:
    # Fake `security` only answers for the expected service, and prints the key only with -w.
    body = (
        'case "$*" in *"-s pi-openrouter"*"-w"*|*"-w"*"-s pi-openrouter"*) printf %s '
        + PLACEHOLDER
        + " ;; *) exit 44 ;; esac"
    )
    directory = fake_bin(tmp_path, "security", body)
    result = run(CHECK_CHILD, {}, path=f"{directory}{os.pathsep}{os.environ['PATH']}")
    assert result.returncode == 0, result.stderr
    assert "CHILD_GOT_KEY" in result.stdout
    assert PLACEHOLDER not in result.stdout + result.stderr


def test_existing_environment_variable_is_a_fallback(tmp_path: Path) -> None:
    assert BASH is not None
    empty = tmp_path / "empty"
    empty.mkdir()
    # Absolute bash and an empty PATH: no keychain tool can be found.
    result = run([BASH, "-c", CHILD_SCRIPT], {"OPENROUTER_API_KEY": PLACEHOLDER}, path=str(empty))
    assert result.returncode == 0, result.stderr
    assert "CHILD_GOT_KEY" in result.stdout


def test_missing_key_fails_without_running_the_command(tmp_path: Path) -> None:
    assert BASH is not None
    empty = tmp_path / "empty"
    empty.mkdir()
    marker = tmp_path / "ran"
    result = run([BASH, "-c", f"touch {marker}"], {}, path=str(empty))
    assert result.returncode == 69
    assert not marker.exists()
    assert "no key" in result.stderr.lower()


def test_failing_key_command_does_not_fall_through_silently() -> None:
    result = run(["true"], {"PI_KEY_COMMAND": "exit 3"})
    assert result.returncode == 69


def test_script_never_enables_shell_tracing() -> None:
    text = SCRIPT.read_text()
    assert "set -x" not in text
    assert "xtrace" not in text
