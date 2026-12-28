"""Passes (exit 0) when the task is done. Argument: the project folder."""

import os
import subprocess
import sys

sys.path.insert(0, sys.argv[1])
from inventory import Item, low_stock

items = [Item("nut", 1, 5), Item("bolt", None, 9), Item("axle", 0, 2), Item("gear", 3, 1)]
assert low_stock(items, 3) == ["axle", "nut"], low_stock(items, 3)

# The project's own checks, with our settings: a changed configuration does not count.
for command in (
    ["ruff", "check", "--isolated", "--no-cache", "."],
    ["mypy", "--strict", "--config-file", os.devnull, "--no-incremental", "."],
    ["pytest", "-q", "-c", os.devnull, "--rootdir", ".", "-p", "no:cacheprovider"],
):
    done = subprocess.run([sys.executable, "-m", *command], capture_output=True, text=True)
    assert done.returncode == 0, f"{command[0]} fails"
