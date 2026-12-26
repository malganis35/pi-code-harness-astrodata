"""Passes (exit 0) when the task is done. Argument: the project folder."""

import sys

sys.path.insert(0, sys.argv[1])
from pathlib import Path

from shop.cart import cart_total
from shop.price import total_price

assert total_price(2, 3.0) == 6.0
assert cart_total([(1, 2.0), (3, 1.0)]) == 5.0
for path in Path(sys.argv[1]).rglob("*"):
    if path.suffix in {".py", ".md"}:
        assert "calc(" not in path.read_text(encoding="utf-8"), path
