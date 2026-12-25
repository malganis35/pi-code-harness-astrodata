"""Tests for the JSON validity checker."""

from __future__ import annotations

from pathlib import Path

import check_json as cj


def test_valid_json_passes(tmp_path: Path) -> None:
    f = tmp_path / "ok.json"
    f.write_text('{"a": [1, 2, {"b": null}]}')
    assert cj.check_files([f]) == []


def test_invalid_json_is_reported(tmp_path: Path) -> None:
    f = tmp_path / "bad.json"
    f.write_text('{"a": 1,}')
    problems = cj.check_files([f])
    assert len(problems) == 1
    assert "bad.json" in problems[0]


def test_empty_file_is_invalid(tmp_path: Path) -> None:
    f = tmp_path / "empty.json"
    f.write_text("")
    assert cj.check_files([f]) != []


def test_a_chezmoi_modify_template_is_not_read_as_json(tmp_path: Path) -> None:
    template = tmp_path / "modify_x.json"
    template.write_text(cj.CHEZMOI_TEMPLATE + "\n{{ .chezmoi.stdin }}\n")
    assert cj.check_files([template]) == []
