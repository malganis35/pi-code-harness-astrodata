#!/usr/bin/env python3
"""Check that every tracked .json file parses."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

GIT = shutil.which("git") or "git"
CHEZMOI_TEMPLATE = "{{- /* chezmoi:modify-template */ -}}"


def check_files(files: list[Path]) -> list[str]:
    problems: list[str] = []
    for file in files:
        try:
            text = file.read_text(encoding="utf-8")
            if text.startswith(CHEZMOI_TEMPLATE):
                continue  # a chezmoi template that produces JSON, tested through chezmoi
            json.loads(text)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            problems.append(f"{file}: invalid JSON ({exc})")
    return problems


def tracked_json(root: Path) -> list[Path]:
    out = subprocess.run(  # noqa: S603
        [GIT, "ls-files", "--cached", "--others", "--exclude-standard", "*.json"],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return [root / line for line in out.splitlines() if (root / line).is_file()]


def main() -> int:
    problems = check_files(tracked_json(Path.cwd()))
    for problem in problems:
        print(f"json: {problem}", file=sys.stderr)
    if not problems:
        print("json: OK")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
