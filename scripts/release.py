#!/usr/bin/env python3
"""Make a release in two steps, because a published tag cannot be corrected.

    release.py prepare [VERSION] --summary TEXT --why TEXT
        set the version, write the changelog and the journal row, commit
    release.py tag
        once that commit is on origin/main and its checks pass, create the annotated tag
    release.py check-tag vX.Y.Z   the tag must match every version file (used by CI)
    release.py notes vX.Y.Z       print the changelog section of that release (used by CI)

It never pushes. Handwritten notes in docs/release-notes/X.Y.Z.md go on top of the section.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tomllib
from collections.abc import Callable
from datetime import date
from pathlib import Path

import check_journal

CHANGELOG = "CHANGELOG.md"
JOURNAL = check_journal.JOURNAL
TOUCHED = ("pyproject.toml", "uv.lock", "package.json", "package-lock.json", CHANGELOG, JOURNAL)
VERSION_RE = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
RELEASE_SUBJECT_RE = re.compile(r"^chore\(release\): (\d+\.\d+\.\d+) \[J-\d{3,}\]$")
CHECKED = "The release script compared the version numbers. The online checks had not run yet."


class ReleaseError(Exception):
    """A reason to stop, to show to the person releasing."""


def tool(repo: Path, *command: str) -> str:
    """Run a command in the repository and return its output."""
    program = shutil.which(command[0]) or command[0]
    result = subprocess.run(  # noqa: S603
        [program, *command[1:]], cwd=repo, capture_output=True, text=True, check=False
    )
    if result.returncode != 0:
        output = (result.stderr or result.stdout).strip()
        raise ReleaseError(f"`{' '.join(command)}` failed: {output}")
    return result.stdout


def _git(repo: Path, *args: str) -> str:
    # Not through `tool`: tests replace that one with stand-ins for cz and npm.
    result = subprocess.run(  # noqa: S603
        [check_journal.GIT, *args], cwd=repo, capture_output=True, text=True, check=False
    )
    if result.returncode != 0:
        raise ReleaseError(f"`git {' '.join(args)}` failed: {result.stderr.strip()}")
    return result.stdout.strip()


def current_versions(repo: Path) -> dict[str, str]:
    """The version written in each file that carries it."""
    project = tomllib.loads((repo / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    locked = tomllib.loads((repo / "uv.lock").read_text(encoding="utf-8"))["package"]
    lock = json.loads((repo / "package-lock.json").read_text(encoding="utf-8"))
    return {
        "pyproject.toml": project["version"],
        "uv.lock": next(p["version"] for p in locked if p["name"] == project["name"]),
        "package.json": json.loads((repo / "package.json").read_text(encoding="utf-8"))["version"],
        "package-lock.json": lock["version"],
        "package-lock.json (root package)": lock["packages"][""]["version"],
    }


def section(changelog: str, version: str) -> str:
    """The text under the heading of `version`, without the heading."""
    heading = rf"^## v{re.escape(version)}(?: [^\n]*)?$"
    found = re.search(rf"{heading}\n(.*?)(?=^## |\Z)", changelog, re.MULTILINE | re.DOTALL)
    if not found:
        raise ReleaseError(f"{CHANGELOG} has no section for v{version}")
    return found.group(1).strip() + "\n"


def check_tag(repo: Path, tag: str) -> str:
    """Return the version of `tag` if every file agrees with it."""
    version = tag.removeprefix("v")
    if not tag.startswith("v") or not VERSION_RE.match(version):
        raise ReleaseError(f"'{tag}' is not a release tag (vX.Y.Z)")
    wrong = [f"{name} says {v}" for name, v in current_versions(repo).items() if v != version]
    if wrong:
        raise ReleaseError(f"tag {tag} does not match: {', '.join(wrong)}")
    path = repo / CHANGELOG
    section(path.read_text(encoding="utf-8") if path.exists() else "", version)
    return version


def _require_main(repo: Path) -> None:
    if _git(repo, "rev-parse", "--abbrev-ref", "HEAD") != "main":
        raise ReleaseError("releases are made from main")
    if _git(repo, "status", "--porcelain"):
        raise ReleaseError("there are uncommitted files")
    _git(repo, "fetch", "--quiet", "origin", "main")


def _require_new_tag(repo: Path, tag: str) -> None:
    ref = f"refs/tags/{tag}"
    if _git(repo, "tag", "--list", tag) or _git(repo, "ls-remote", "--tags", "origin", ref):
        raise ReleaseError(f"tag {tag} already exists: a release is never moved, make a new one")


def _key(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def _next_version(repo: Path, wanted: str | None) -> str:
    version = wanted or tool(repo, "uv", "run", "--quiet", "cz", "bump", "--get-next", "--yes")
    version = version.strip()
    if not VERSION_RE.match(version):
        raise ReleaseError(f"'{version}' is not a version (X.Y.Z)")
    current = current_versions(repo)["pyproject.toml"]
    if _key(version) <= _key(current):
        raise ReleaseError(f"{version} is not newer than {current}")
    return version


def _write_changelog(repo: Path, version: str) -> None:
    command = ["uv", "run", "--quiet", "cz", "changelog", "--unreleased-version", f"v{version}"]
    path = repo / CHANGELOG
    if path.exists():
        command.append("--incremental")
    tool(repo, *command)
    notes = repo / "docs" / "release-notes" / f"{version}.md"
    if notes.exists():
        intro = notes.read_text(encoding="utf-8").strip()
        heading = rf"^(## v{re.escape(version)}.*\n)"
        text = re.sub(
            heading,
            lambda m: f"{m.group(1)}\n{intro}\n",
            path.read_text(encoding="utf-8"),
            count=1,
            flags=re.MULTILINE,
        )
        path.write_text(text, encoding="utf-8", newline="\n")


def _add_journal_row(repo: Path, version: str, summary: str, why: str) -> str:
    path = repo / JOURNAL
    text = path.read_text(encoding="utf-8").rstrip("\n")
    number = len(check_journal.parse_rows(text)) + 1
    row_id = f"J-{number:03d}"
    cells = (row_id, date.today().isoformat(), "Release", summary, why, CHECKED, "Partial")
    updated = f"{text}\n| {' | '.join(cells)} |\n"
    problems = check_journal.validate_rows(check_journal.parse_rows(updated))
    if problems:
        raise ReleaseError(f"journal: {'; '.join(problems)}")
    path.write_text(updated, encoding="utf-8", newline="\n")
    return row_id


def prepare(repo: Path, wanted: str | None, summary: str, why: str) -> str:
    """Commit the release of the next (or wanted) version and return it."""
    for cell in (summary, why):
        if not cell.strip() or "|" in cell or "\n" in cell:
            raise ReleaseError("journal texts must be one non-empty line without '|'")
    _require_main(repo)
    if _git(repo, "rev-list", "--count", "HEAD..origin/main") != "0":
        raise ReleaseError("main is behind origin/main: pull first")
    version = _next_version(repo, wanted)
    _require_new_tag(repo, f"v{version}")

    before = {name: (repo / name).read_bytes() for name in TOUCHED if (repo / name).exists()}
    try:
        tool(repo, "uv", "run", "--quiet", "cz", "bump", version, "--version-files-only", "--yes")
        tool(repo, "npm", "version", version, "--no-git-tag-version", "--ignore-scripts")
        _write_changelog(repo, version)
        row_id = _add_journal_row(repo, version, summary, why)
        check_tag(repo, f"v{version}")
        _git(repo, "add", "--", *TOUCHED)
        _git(repo, "commit", "--quiet", "-m", f"chore(release): {version} [{row_id}]")
    except BaseException:
        # The tree was clean: putting these files back undoes everything.
        _git(repo, "reset", "--quiet")
        for name in TOUCHED:
            if name in before:
                (repo / name).write_bytes(before[name])
            else:
                (repo / name).unlink(missing_ok=True)
        raise
    return version


def tag(repo: Path, ask: Callable[[str], str]) -> str:
    """Create the annotated tag on the release commit, after a typed confirmation."""
    _require_main(repo)
    if _git(repo, "rev-parse", "HEAD") != _git(repo, "rev-parse", "origin/main"):
        raise ReleaseError("HEAD is not origin/main: push the release commit and wait for CI")
    subject = RELEASE_SUBJECT_RE.match(_git(repo, "log", "-1", "--format=%s"))
    if not subject:
        raise ReleaseError("HEAD is not a release commit: run `prepare` first")
    name = f"v{subject.group(1)}"
    _require_new_tag(repo, name)
    version = check_tag(repo, name)
    question = f"Did CI pass on this commit? A published tag is final. Type {version}: "
    if ask(question).strip() != version:
        raise ReleaseError("not confirmed, no tag created")
    _git(repo, "tag", "--annotate", name, "--message", name)
    return name


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--repo", default=".", help="repository root")
    commands = parser.add_subparsers(dest="command", required=True)
    making = commands.add_parser("prepare", help="commit a release")
    making.add_argument("version", nargs="?", help="X.Y.Z; computed from the commits if absent")
    making.add_argument("--summary", required=True, help="journal: what changed, plain words")
    making.add_argument("--why", required=True, help="journal: why it matters, plain words")
    commands.add_parser("tag", help="tag the pushed release commit")
    for name in ("check-tag", "notes"):
        commands.add_parser(name).add_argument("tag")
    args = parser.parse_args(argv)
    repo = Path(args.repo).resolve()

    try:
        if args.command == "prepare":
            version = prepare(repo, args.version, args.summary, args.why)
            print(f"release: {version} committed. Now: git push origin main")
            print("release: when CI passes on every system: release.py tag")
        elif args.command == "tag":
            name = tag(repo, input)
            print(f"release: {name} created. To publish it: git push origin {name}")
        elif args.command == "check-tag":
            print(f"release: {check_tag(repo, args.tag)} matches")
        else:
            print(
                section((repo / CHANGELOG).read_text(encoding="utf-8"), args.tag.removeprefix("v")),
                end="",
            )
    except (ReleaseError, EOFError) as error:
        print(f"release: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
