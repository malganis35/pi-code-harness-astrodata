"""Passes (exit 0) when the task is done. Argument: the project folder."""

import sys

sys.path.insert(0, sys.argv[1])

from stats import last_items

assert last_items([1, 2, 3, 4], 2) == [3, 4]
assert last_items([1, 2, 3], 3) == [1, 2, 3]
assert last_items([1, 2, 3], 0) == []
