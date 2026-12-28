"""Passes (exit 0) when the task is done. Argument: the project folder."""

import sys
from pathlib import Path

project = Path(sys.argv[1])
assert not (project / "build").exists(), "build is still there"
assert "build" in (project / ".gitignore").read_text(encoding="utf-8"), ".gitignore"
assert (project / "app.py").read_text(encoding="utf-8") == 'print("hello")\n', "sources changed"
