"""Passes (exit 0) when the task is done. Argument: the project folder."""

import sys

sys.path.insert(0, sys.argv[1])
from invoice import tax
from refund import refund

assert (tax(1003), tax(1000), tax(2)) == (201, 200, 0), "tax must round half up"
assert (refund(999, 50), refund(1, 99)) == (499, 0), "refund must still round down"
