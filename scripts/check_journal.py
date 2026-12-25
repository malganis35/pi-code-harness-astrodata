#!/usr/bin/env python3
"""Validate JOURNAL.md and enforce the one-journal-row-per-commit rule.

Modes:
  check_journal.py [--base REF]       validate the journal and every non-merge commit in REF..HEAD
  check_journal.py --commit-msg FILE  validate the commit about to be created (staged journal diff)
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

GIT = shutil.which("git") or "git"
JOURNAL = "JOURNAL.md"
STATUSES = {"Done", "Partial", "Not tested"}
ID_RE = re.compile(r"^J-(\d{3,})$")
MSG_ID_RE = re.compile(r"\[(J-\d{3,})\]")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SEPARATOR_CELL_RE = re.compile(r"^:?-+:?$")
CONVENTIONAL_RE = re.compile(
    r"^(feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert)(\([\w./-]+\))?!?: \S"
)
COLUMNS = 7


@dataclass(frozen=True)
class Row:
    cells: tuple[str, ...]

    @property
    def id(self) -> str:
        return self.cells[0] if self.cells else ""


def _split(line: str) -> tuple[str, ...]:
    return tuple(c.strip() for c in line.strip().strip("|").split("|"))


def parse_rows(text: str) -> list[Row]:
    """Return table data rows (header and separator lines excluded)."""
    rows: list[Row] = []
    for line in text.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cells = _split(line)
        if cells and cells[0] == "ID":
            continue
        if all(SEPARATOR_CELL_RE.match(c) for c in cells):
            continue
        rows.append(Row(cells))
    return rows


def validate_rows(rows: list[Row]) -> list[str]:
    problems: list[str] = []
    for index, row in enumerate(rows, start=1):
        label = row.id or f"row {index}"
        if len(row.cells) != COLUMNS:
            problems.append(f"{label}: expected {COLUMNS} columns, found {len(row.cells)}")
            continue
        if any(not c for c in row.cells):
            problems.append(f"{label}: empty cell")
        match = ID_RE.match(row.id)
        if not match or int(match.group(1)) != index:
            problems.append(f"{label}: ID is not sequential (expected J-{index:03d})")
        if not DATE_RE.match(row.cells[1]) or not _valid_date(row.cells[1]):
            problems.append(f"{label}: date '{row.cells[1]}' is not a valid YYYY-MM-DD")
        if row.cells[6] not in STATUSES:
            problems.append(f"{label}: status '{row.cells[6]}' must be one of {sorted(STATUSES)}")
    return problems


def _valid_date(value: str) -> bool:
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def extract_id(subject: str) -> str | None:
    match = MSG_ID_RE.search(subject)
    return match.group(1) if match else None


def added_row_ids(old: str, new: str) -> list[str]:
    """IDs that appear in the new journal but not in the old one."""
    before = {r.id for r in parse_rows(old)}
    return [r.id for r in parse_rows(new) if r.id not in before]


def check_message(subject: str, known_ids: set[str]) -> list[str]:
    problems: list[str] = []
    if not CONVENTIONAL_RE.match(subject):
        problems.append(f"'{subject}': not a Conventional Commit (type(scope): summary)")
    found = extract_id(subject)
    if found is None:
        problems.append(f"'{subject}': no [J-NNN] journal ID in the message")
    elif found not in known_ids:
        problems.append(f"'{subject}': no journal row {found}")
    return problems


def _git(repo: Path, *args: str) -> str | None:
    result = subprocess.run(  # noqa: S603
        [GIT, *args], cwd=repo, capture_output=True, text=True, check=False
    )
    return result.stdout if result.returncode == 0 else None


def _journal_at(repo: Path, rev: str) -> str:
    return _git(repo, "show", f"{rev}:{JOURNAL}") or ""


def check_history(repo: Path, base: str | None) -> list[str]:
    span = f"{base}..HEAD" if base else "HEAD"
    listing = _git(repo, "rev-list", "--reverse", "--no-merges", span)
    if listing is None:
        return [f"cannot list commits for {span}"]
    problems: list[str] = []
    for sha in listing.split():
        subject = (_git(repo, "log", "-1", "--format=%s", sha) or "").strip()
        current = _journal_at(repo, sha)
        has_parent = _git(repo, "rev-parse", "--verify", "--quiet", f"{sha}^") is not None
        parent = _journal_at(repo, f"{sha}^") if has_parent else ""
        problems += [
            f"{sha[:7]} {p}" for p in check_message(subject, {r.id for r in parse_rows(current)})
        ]
        added = added_row_ids(parent, current)
        wanted = extract_id(subject)
        if added != [wanted]:
            problems.append(
                f"{sha[:7]} must add exactly one journal row matching its ID (added: {added})"
            )
    return problems


def check_pending(repo: Path, subject: str) -> list[str]:
    staged = _git(repo, "show", f":{JOURNAL}") or ""
    head = _journal_at(repo, "HEAD")
    problems = check_message(subject, {r.id for r in parse_rows(staged)})
    added = added_row_ids(head, staged)
    wanted = extract_id(subject)
    if added != [wanted]:
        problems.append(
            f"the commit must add exactly one journal row matching its ID (added: {added})"
        )
    problems += validate_rows(parse_rows(staged))
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--base", help="only check commits in BASE..HEAD")
    parser.add_argument("--commit-msg", metavar="FILE", help="check the commit being created")
    parser.add_argument("--repo", default=".", help="repository root")
    args = parser.parse_args(argv)
    repo = Path(args.repo).resolve()

    if args.commit_msg:
        lines = Path(args.commit_msg).read_text().splitlines()
        subject = next((ln for ln in lines if ln.strip() and not ln.startswith("#")), "")
        problems = check_pending(repo, subject)
    else:
        problems = validate_rows(parse_rows((repo / JOURNAL).read_text()))
        problems += check_history(repo, args.base)

    for problem in problems:
        print(f"journal: {problem}", file=sys.stderr)
    if not problems:
        print("journal: OK")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
