"""Passes (exit 0) when the task is done. Argument: the project folder."""

import copy
import sys

sys.path.insert(0, sys.argv[1])
from config import load

defaults = {"db": {"port": 5432, "ssl": True, "host": "a"}, "tags": ["x", "y"], "rate": 1.5}
file = {"db": {"host": "b", "port": None}, "tags": ["z"]}
before = copy.deepcopy((defaults, file))
assert load(defaults, file, {}) == {
    "db": {"port": 5432, "ssl": True, "host": "b"},
    "tags": ["z"],
    "rate": 1.5,
}, "merge"
env = {"APP__DB__PORT": "6000", "app__db__ssl": "No", "APP__TAGS": " a , b ", "APP__RATE": "2"}
got = load(defaults, file, {**env, "APP__NOPE": "1", "APP__DB__NOPE": "1", "HOME": "/x"})
assert got == {"db": {"port": 6000, "ssl": False, "host": "b"}, "tags": ["a", "b"], "rate": 2.0}, (
    "environment"
)
assert load(defaults, {}, {"APP__TAGS": ""})["tags"] == [], "empty list"
assert (defaults, file) == before, "arguments modified"
try:
    load(defaults, {}, {"APP__DB__SSL": "maybe"})
except ValueError:
    pass
else:
    raise AssertionError("ValueError expected")
