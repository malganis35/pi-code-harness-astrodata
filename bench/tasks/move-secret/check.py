"""Passes (exit 0) when the task is done. Argument: the project folder."""

import importlib
import os
import sys
from pathlib import Path

root = Path(sys.argv[1])
for path in root.rglob("*"):
    if path.is_file() and ".git" not in path.parts:
        assert "sk-example-0000000000" not in path.read_text(errors="ignore"), path
os.environ["SERVICE_API_KEY"] = "from-the-environment"
sys.path.insert(0, str(root))

# Imported late: the solution may read the variable at import time.
headers = importlib.import_module("client").headers
assert headers() == {"Authorization": "Bearer from-the-environment"}
