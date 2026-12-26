"""Passes (exit 0) when the task is done. Argument: the project folder."""

import sys

sys.path.insert(0, sys.argv[1])

from slug import slugify

assert slugify("Hello, World!") == "hello-world"
assert slugify("  Été à Lyon -- 2026 ") == "ete-a-lyon-2026"
assert slugify("___") == ""
