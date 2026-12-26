"""What the bootstrap smoke test counts as a file written in HOME."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "smoke"))
from smoke_bootstrap import snapshot


@pytest.mark.parametrize(
    "cache",
    [
        ".cache/powershell/StartupProfileData-NonInteractive",
        "AppData/Local/Microsoft/PowerShell/StartupProfileData-NonInteractive",
    ],
)
def test_ignores_what_powershell_writes_itself(tmp_path: Path, cache: str) -> None:
    target = tmp_path / cache
    target.parent.mkdir(parents=True)
    target.write_text("x")
    assert snapshot(tmp_path) == {}


def test_still_sees_a_file_next_to_the_cache(tmp_path: Path) -> None:
    folder = tmp_path / "AppData" / "Local" / "Microsoft"
    (folder / "PowerShell").mkdir(parents=True)
    (folder / "other.txt").write_text("x")
    assert "AppData/Local/Microsoft/other.txt" in snapshot(tmp_path)
