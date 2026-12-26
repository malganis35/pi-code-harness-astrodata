"""Passes (exit 0) when the task is done. Argument: the project folder."""

import sys
from pathlib import Path

answer = (Path(sys.argv[1]) / "answer.txt").read_text(encoding="utf-8").split()
assert answer in (["app/limits.py", "7"], ["./app/limits.py", "7"]), answer
