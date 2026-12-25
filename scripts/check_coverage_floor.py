#!/usr/bin/env python3
"""Coverage floor ratchet: coverage-floor.json may only go up.

check_coverage_floor.py get KEY            print the floor for KEY
check_coverage_floor.py check [--base REF] validate the file, and compare with REF (default HEAD)
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

GIT = shutil.which("git") or "git"
FLOOR_FILE = "coverage-floor.json"


def validate(floor: dict[str, object]) -> list[str]:
    problems: list[str] = []
    for key, value in floor.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            problems.append(f"{key}: floor must be a number, got {value!r}")
        elif not 0 <= value <= 100:
            problems.append(f"{key}: floor {value} is outside 0..100")
    return problems


def compare(new: dict[str, float], old: dict[str, float]) -> list[str]:
    problems: list[str] = []
    for key, previous in old.items():
        if key not in new:
            problems.append(f"{key}: floor removed (was {previous})")
        elif new[key] < previous:
            problems.append(f"{key}: floor lowered from {previous} to {new[key]}")
    return problems


def _load(path: Path) -> dict[str, object]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise SystemExit(f"{path}: expected a JSON object")
    return data


def _committed(ref: str) -> dict[str, float] | None:
    result = subprocess.run(  # noqa: S603
        [GIT, "show", f"{ref}:{FLOOR_FILE}"], capture_output=True, text=True, check=False
    )
    if result.returncode != 0:
        return None
    return {k: float(v) for k, v in json.loads(result.stdout).items()}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    sub = parser.add_subparsers(dest="cmd", required=True)
    get = sub.add_parser("get")
    get.add_argument("key")
    check = sub.add_parser("check")
    check.add_argument("--base", default="HEAD")
    args = parser.parse_args(argv)

    floor = _load(Path(FLOOR_FILE))
    if args.cmd == "get":
        if args.key not in floor:
            print(f"coverage: no floor for '{args.key}'", file=sys.stderr)
            return 1
        print(floor[args.key])
        return 0

    problems = validate(floor)
    if not problems:
        old = _committed(args.base)
        if old is not None:
            problems = compare({k: float(v) for k, v in floor.items()}, old)  # type: ignore[arg-type]
    for problem in problems:
        print(f"coverage: {problem}", file=sys.stderr)
    if not problems:
        print("coverage floor: OK")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
