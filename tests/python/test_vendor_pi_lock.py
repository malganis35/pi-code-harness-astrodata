"""Tests for scripts/vendor_pi_lock.py (no network)."""

from __future__ import annotations

import json
from typing import Any

import pytest
import vendor_pi_lock

RELEASE: dict[str, Any] = {
    "version": "1.0.0",
    "sourceCommit": "abc",
    "packages": [{"name": "@scope/a", "version": "1.0.0", "integrity": "sha512-a"}],
}


def lock() -> dict[str, Any]:
    return {
        "packages": {
            "": {"name": "root"},
            "node_modules/@scope/a": {"version": "1.0.0"},
            "node_modules/b": {"version": "2.0.0", "integrity": "sha512-b"},
        }
    }


def test_missing_hashes_are_filled_and_existing_ones_kept() -> None:
    packages = vendor_pi_lock.fill_integrity(lock(), RELEASE)["packages"]
    assert packages["node_modules/@scope/a"]["integrity"] == "sha512-a"
    assert packages["node_modules/b"]["integrity"] == "sha512-b"


def test_a_package_without_published_hash_is_an_error() -> None:
    bad = lock()
    bad["packages"]["node_modules/@scope/a"]["version"] = "9.9.9"
    with pytest.raises(ValueError, match=r"@scope/a@9\.9\.9"):
        vendor_pi_lock.fill_integrity(bad, RELEASE)


def test_main_needs_a_version() -> None:
    assert vendor_pi_lock.main([]) == 64


def test_main_writes_both_files(
    monkeypatch: pytest.MonkeyPatch, tmp_path_factory: pytest.TempPathFactory
) -> None:
    root = tmp_path_factory.mktemp("repo")
    base = f"{vendor_pi_lock.API}/1.0.0"
    pages = {
        base: json.dumps(RELEASE),
        f"{base}/package.json": "{}",
        f"{base}/package-lock.json": json.dumps(lock()),
    }
    monkeypatch.setattr(vendor_pi_lock, "fetch", pages.__getitem__)
    monkeypatch.setattr(vendor_pi_lock, "__file__", str(root / "scripts" / "vendor_pi_lock.py"))
    assert vendor_pi_lock.main(["1.0.0"]) == 0
    written = json.loads((root / "vendor" / "pi" / "package-lock.json").read_text())
    assert written["packages"]["node_modules/@scope/a"]["integrity"] == "sha512-a"
    assert (root / "vendor" / "pi" / "package.json").read_text() == "{}\n"
