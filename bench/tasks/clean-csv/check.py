"""Passes (exit 0) when the task is done. Argument: the project folder."""

import csv
import sys
from pathlib import Path

with (Path(sys.argv[1]) / "clean.csv").open(newline="", encoding="utf-8") as handle:
    rows = list(csv.reader(handle))
assert rows == [["name", "email"], ["Ana", "ana@example.com"], ["Cleo", "cleo@example.com"]], rows
