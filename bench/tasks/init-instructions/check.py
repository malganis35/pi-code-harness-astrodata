"""Passes (exit 0) when the task is done. Argument: the project folder."""

import sys
from pathlib import Path

text = (Path(sys.argv[1]) / "AGENTS.md").read_text(encoding="utf-8")
for heading in ("## Project", "## Commands", "## Layout", "## Conventions", "## Do not"):
    assert heading in text, f"missing {heading}"
assert ".[dev]" not in text, "wrong install command: dev is a dependency group, not an extra"
