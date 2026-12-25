"""Tests for the journal checker: format, sequence, and one-row-per-commit rule."""

from __future__ import annotations

import subprocess
from pathlib import Path

import check_journal as cj
import pytest

HEADER = (
    "# Journal\n\n"
    "| ID | Date | Step | What changed (plain words) | Why it matters "
    "| How it was checked | Status |\n"
    "|----|------|------|----------------------------|----------------|--------------------|--------|\n"
)


def row(n: int, status: str = "Done", date: str = "2026-12-25") -> str:
    return f"| J-{n:03d} | {date} | 1.1 | Did a thing. | It helps. | Looked at it. | {status} |\n"


def test_parse_valid_rows() -> None:
    rows = cj.parse_rows(HEADER + row(1) + row(2))
    assert [r.id for r in rows] == ["J-001", "J-002"]


def test_parse_ignores_text_outside_table() -> None:
    assert cj.parse_rows("hello\n\nno table here\n") == []


@pytest.mark.parametrize(
    ("text", "fragment"),
    [
        (HEADER + row(1, status="Finished"), "status"),
        (HEADER + row(1, date="25/12/2026"), "date"),
        (HEADER + row(1) + row(3), "sequential"),
        (HEADER + row(1) + row(1), "sequential"),
        (HEADER + "| J-001 | 2026-12-25 | 1.1 | only | four |\n", "7 columns"),
        (HEADER + "| J-001 | 2026-12-25 | 1.1 |  | b | c | Done |\n", "empty"),
    ],
)
def test_validate_rejects_bad_rows(text: str, fragment: str) -> None:
    problems = cj.validate_rows(cj.parse_rows(text))
    assert any(fragment in p for p in problems), problems


def test_validate_accepts_good_journal() -> None:
    assert cj.validate_rows(cj.parse_rows(HEADER + row(1) + row(2, "Partial"))) == []


def test_extract_id() -> None:
    assert cj.extract_id("feat(x): thing [J-012]") == "J-012"
    assert cj.extract_id("feat(x): thing") is None
    assert cj.extract_id("feat(x): [J-12] short id") is None


def test_added_rows_counts_only_new_table_rows() -> None:
    old = HEADER + row(1)
    new = HEADER + row(1) + row(2)
    assert cj.added_row_ids(old, new) == ["J-002"]
    assert cj.added_row_ids(new, new) == []


def test_added_rows_detects_edit_of_existing_row_as_not_new() -> None:
    old = HEADER + row(1)
    new = HEADER + row(1, status="Partial")
    # an edited row is a new line but its ID already existed: not a newly added ID
    assert cj.added_row_ids(old, new) == []


def test_check_commit_message_ok_and_missing() -> None:
    assert cj.check_message("fix(a): b [J-004]", {"J-004"}) == []
    assert any("no [J-NNN]" in p for p in cj.check_message("fix(a): b", {"J-004"}))
    assert any("no journal row" in p for p in cj.check_message("fix(a): b [J-009]", {"J-004"}))


def test_conventional_commit_format() -> None:
    assert cj.check_message("not conventional [J-001]", {"J-001"}) != []
    assert cj.check_message("feat!: breaking [J-001]", {"J-001"}) == []


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    ).stdout


def make_repo(tmp_path: Path) -> Path:
    _git(tmp_path, "init", "-q", "-b", "main")
    return tmp_path


def commit(repo: Path, message: str, journal: str | None) -> None:
    if journal is not None:
        (repo / "JOURNAL.md").write_text(journal)
    (repo / "f.txt").write_text(message)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", message)


def test_history_passes_when_each_commit_adds_one_row(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    commit(repo, "docs: first [J-001]", HEADER + row(1))
    commit(repo, "docs: second [J-002]", HEADER + row(1) + row(2))
    assert cj.check_history(repo, base=None) == []


def test_history_fails_for_commit_without_id(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    commit(repo, "docs: first [J-001]", HEADER + row(1))
    commit(repo, "docs: forgot the id", None)
    assert any("no [J-NNN]" in p for p in cj.check_history(repo, base=None))


def test_history_fails_for_commit_without_new_row(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    commit(repo, "docs: first [J-001]", HEADER + row(1))
    commit(repo, "docs: claims row [J-002]", None)
    assert any("exactly one" in p for p in cj.check_history(repo, base=None))


def test_history_fails_for_commit_with_two_rows(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    commit(repo, "docs: first [J-001]", HEADER + row(1))
    commit(repo, "docs: two rows [J-002]", HEADER + row(1) + row(2) + row(3))
    assert any("exactly one" in p for p in cj.check_history(repo, base=None))


def test_history_skips_merge_commits(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    commit(repo, "docs: first [J-001]", HEADER + row(1))
    _git(repo, "checkout", "-q", "-b", "side")
    commit(repo, "docs: side [J-002]", HEADER + row(1) + row(2))
    _git(repo, "checkout", "-q", "main")
    _git(repo, "merge", "--no-ff", "-q", "-m", "Merge branch side", "side")
    assert cj.check_history(repo, base=None) == []


def test_pending_requires_exactly_one_new_staged_row(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    commit(repo, "docs: first [J-001]", HEADER + row(1))
    (repo / "JOURNAL.md").write_text(HEADER + row(1) + row(2))
    _git(repo, "add", "-A")
    assert cj.check_pending(repo, "docs: next [J-002]") == []
    assert any("exactly one" in p for p in cj.check_pending(repo, "docs: next [J-003]"))


def test_pending_fails_when_journal_not_staged(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    commit(repo, "docs: first [J-001]", HEADER + row(1))
    (repo / "g.txt").write_text("x")
    _git(repo, "add", "-A")
    assert any("exactly one" in p for p in cj.check_pending(repo, "docs: next [J-002]"))


def test_validate_rejects_impossible_calendar_date() -> None:
    problems = cj.validate_rows(cj.parse_rows(HEADER + row(1, date="2026-13-45")))
    assert any("date" in p for p in problems)
