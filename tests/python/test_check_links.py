"""Tests for the documentation link checker."""

from __future__ import annotations

from pathlib import Path

import check_links as cl


def write(root: Path, name: str, text: str) -> None:
    p = root / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def test_slug_matches_github_style() -> None:
    assert cl.slugify("Hello, World! (v2)") == "hello-world-v2"
    assert cl.slugify("a. Does `tool_call` work?") == "a-does-tool_call-work"


def test_valid_links_pass(tmp_path: Path) -> None:
    write(tmp_path, "a.md", "# Title\n\nSee [b](docs/b.md#section-one) and [self](#title).\n")
    write(tmp_path, "docs/b.md", "## Section one\n")
    assert cl.check_files(tmp_path, [tmp_path / "a.md", tmp_path / "docs/b.md"]) == []


def test_missing_file_is_reported(tmp_path: Path) -> None:
    write(tmp_path, "a.md", "[x](nope.md)\n")
    problems = cl.check_files(tmp_path, [tmp_path / "a.md"])
    assert len(problems) == 1
    assert "nope.md" in problems[0]


def test_missing_anchor_is_reported(tmp_path: Path) -> None:
    write(tmp_path, "a.md", "# Real\n\n[x](#missing)\n")
    assert any("#missing" in p for p in cl.check_files(tmp_path, [tmp_path / "a.md"]))


def test_external_and_mail_links_are_ignored(tmp_path: Path) -> None:
    write(tmp_path, "a.md", "[x](https://example.invalid/x) [m](mailto:a@b.invalid)\n")
    assert cl.check_files(tmp_path, [tmp_path / "a.md"]) == []


def test_links_inside_code_are_ignored(tmp_path: Path) -> None:
    write(tmp_path, "a.md", "```\n[x](nope.md)\n```\n\nInline `[y](nope2.md)` too.\n")
    assert cl.check_files(tmp_path, [tmp_path / "a.md"]) == []


def test_duplicate_headings_get_numbered_slugs(tmp_path: Path) -> None:
    write(tmp_path, "a.md", "# Same\n\n# Same\n\n[x](#same-1)\n")
    assert cl.check_files(tmp_path, [tmp_path / "a.md"]) == []
