#!/usr/bin/env python3
"""Refresh vendor/pi/ from the files the official Pi installer uses for one release.

The published lockfile has no integrity hash for Pi's own packages. The hashes are
in the release metadata of the same version, so they are copied in: `npm ci` then
verifies every package.

Usage: uv run python scripts/vendor_pi_lock.py <version>
"""

from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path
from typing import Any

API = "https://pi.dev/api/installer/releases"


def fill_integrity(lock: dict[str, Any], release: dict[str, Any]) -> dict[str, Any]:
    known = {(p["name"], p["version"]): p["integrity"] for p in release["packages"]}
    for path, entry in lock["packages"].items():
        if not path or "integrity" in entry:
            continue
        name = path.rsplit("node_modules/", 1)[-1]
        key = (name, entry["version"])
        if key not in known:
            raise ValueError(f"no integrity hash published for {name}@{entry['version']}")
        entry["integrity"] = known[key]
    return lock


def fetch(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": "pi-code-harness"})  # noqa: S310
    with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310
        body: bytes = response.read()
    return body.decode("utf-8")


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("usage: vendor_pi_lock.py <version>", file=sys.stderr)
        return 64
    base = f"{API}/{argv[0]}"
    release = json.loads(fetch(base))
    lock = fill_integrity(json.loads(fetch(f"{base}/package-lock.json")), release)
    target = Path(__file__).resolve().parents[1] / "vendor" / "pi"
    target.mkdir(parents=True, exist_ok=True)
    (target / "package.json").write_text(
        fetch(f"{base}/package.json").rstrip("\n") + "\n", encoding="utf-8", newline="\n"
    )
    (target / "package-lock.json").write_text(
        json.dumps(lock, indent="\t") + "\n", encoding="utf-8", newline="\n"
    )
    print(f"vendor/pi updated to Pi {release['version']} ({release['sourceCommit']})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
