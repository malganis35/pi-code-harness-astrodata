"""Passes (exit 0) when the task is done. Argument: the project folder."""

import sys

sys.path.insert(0, sys.argv[1])
from split import split

assert split(100, {"b": 1, "a": 1, "c": 1}) == {"a": 34, "b": 33, "c": 33}, "tie by name"
assert split(100, {"a": 1, "b": 2}) == {"a": 33, "b": 67}, "largest remainder"
assert split(5, {"a": 0, "b": 1, "c": 1}) == {"a": 0, "b": 3, "c": 2}, "weight 0"
assert split(-100, {"a": 1, "b": 1, "c": 1}) == {"a": -34, "b": -33, "c": -33}, "refund"
big = 10**20 - 1
assert split(big, {"a": 1, "b": 1}) == {"a": big // 2 + 1, "b": big // 2}, "large totals"
for weights in ({}, {"a": 0}, {"a": 2, "b": -1}):
    try:
        split(10, weights)
    except ValueError:
        continue
    raise AssertionError(f"ValueError expected for {weights}")
