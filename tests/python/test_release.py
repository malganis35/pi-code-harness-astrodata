"""Tests for the release script: real Git with a local remote, stand-ins for cz and npm."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest
import release

HEADER = (
    "# Journal\n\n"
    "| ID | Date | Step | What changed (plain words) | Why it matters "
    "| How it was checked | Status |\n"
    "|----|------|------|----------------------------|----------------|--------------------|--------|\n"
    "| J-001 | 2026-12-25 | 1.1 | Did a thing. | It helps. | Looked at it. | Done |\n"
)


def git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=repo, check=True, capture_output=True, text=True
    ).stdout.strip()


def write_versions(repo: Path, version: str) -> None:
    (repo / "pyproject.toml").write_text(f'[project]\nname = "tools"\nversion = "{version}"\n')
    (repo / "uv.lock").write_text(
        'version = 1\n\n[[package]]\nname = "dep"\nversion = "9.9.9"\n\n'
        f'[[package]]\nname = "tools"\nversion = "{version}"\n'
    )
    package = {"name": "harness", "version": version}
    (repo / "package.json").write_text(json.dumps(package))
    (repo / "package-lock.json").write_text(json.dumps(package | {"packages": {"": package}}))


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    (tmp_path / "gitconfig").write_text("[user]\nname = Test\nemail = test@example.invalid\n")
    git(tmp_path, "init", "--quiet", "--bare", "--initial-branch=main", "origin.git")
    git(tmp_path, "clone", "--quiet", "origin.git", "work")
    work = tmp_path / "work"
    git(work, "checkout", "--quiet", "-B", "main")
    write_versions(work, "0.0.0")
    (work / "JOURNAL.md").write_text(HEADER)
    git(work, "add", "-A")
    git(work, "commit", "--quiet", "-m", "feat: start [J-001]")
    git(work, "push", "--quiet", "origin", "main")
    return work


@pytest.fixture
def tools(monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    """Fake `cz` and `npm`: they change the same files as the real ones."""
    calls: list[list[str]] = []

    def fake(repo: Path, *command: str) -> str:
        calls.append(list(command))
        if "--get-next" in command:
            return "0.1.0\n"
        if "bump" in command:
            write_versions(repo, command[command.index("bump") + 1])
        if "changelog" in command:
            tag = command[command.index("--unreleased-version") + 1]
            path = repo / "CHANGELOG.md"
            old = path.read_text() if path.exists() else ""
            path.write_text(f"## {tag} (2026-12-28)\n\n### Feat\n\n- new in {tag}\n\n{old}")
        return ""

    monkeypatch.setattr(release, "tool", fake)
    return calls


def prepare(repo: Path, version: str | None = None) -> str:
    return release.prepare(repo, version, "First release.", "A fixed version to install.")


def push(repo: Path) -> None:
    git(repo, "push", "--quiet", "origin", "main")


def test_prepare_commits_versions_changelog_and_journal(repo: Path, tools: list[list[str]]) -> None:
    assert prepare(repo) == "0.1.0"
    assert git(repo, "log", "-1", "--format=%s") == "chore(release): 0.1.0 [J-002]"
    assert set(release.current_versions(repo).values()) == {"0.1.0"}
    last = (repo / "JOURNAL.md").read_text().splitlines()[-1]
    assert re.fullmatch(r"\| J-002 \| \d{4}-\d{2}-\d{2} \| Release \| First release\. .*\|", last)
    assert last.endswith("| Partial |")
    assert git(repo, "status", "--porcelain") == ""
    assert git(repo, "tag") == ""


def test_prepare_writes_utf8_with_unix_line_ends(repo: Path, tools: list[list[str]]) -> None:
    release.prepare(repo, "0.1.0", "Version numérotée.", "Why.")
    assert b"\r" not in (repo / "JOURNAL.md").read_bytes()
    assert "Version numérotée.".encode() in (repo / "JOURNAL.md").read_bytes()


def test_prepare_inserts_the_handwritten_notes(repo: Path, tools: list[list[str]]) -> None:
    notes = repo / "docs" / "release-notes"
    notes.mkdir(parents=True)
    (notes / "0.1.0.md").write_text("Read this first.\n")
    git(repo, "add", "-A")
    git(repo, "commit", "--quiet", "-m", "docs: notes")
    prepare(repo)
    text = (repo / "CHANGELOG.md").read_text()
    assert text.startswith("## v0.1.0 (2026-12-28)\n\nRead this first.\n\n### Feat\n")


def test_second_release_adds_to_the_changelog(repo: Path, tools: list[list[str]]) -> None:
    prepare(repo)
    prepare(repo, "0.2.0")
    assert any("--incremental" in call for call in tools)
    assert "new in v0.1.0" in release.section((repo / "CHANGELOG.md").read_text(), "0.1.0")
    assert "new in v0.2.0" not in release.section((repo / "CHANGELOG.md").read_text(), "0.1.0")


@pytest.mark.parametrize(
    ("version", "fragment"), [("1.0", "not a version"), ("0.0.0", "not newer")]
)
def test_prepare_refuses_a_bad_version(
    repo: Path, tools: list[list[str]], version: str, fragment: str
) -> None:
    with pytest.raises(release.ReleaseError, match=fragment):
        prepare(repo, version)


@pytest.mark.parametrize("cell", ["a | b", "two\nlines", " "])
def test_prepare_refuses_text_that_breaks_the_journal(
    repo: Path, tools: list[list[str]], cell: str
) -> None:
    with pytest.raises(release.ReleaseError, match="journal"):
        release.prepare(repo, "0.1.0", cell, "Why.")
    assert git(repo, "status", "--porcelain") == ""


def test_prepare_refuses_another_branch(repo: Path, tools: list[list[str]]) -> None:
    git(repo, "checkout", "--quiet", "-b", "side")
    with pytest.raises(release.ReleaseError, match="main"):
        prepare(repo)


def test_prepare_refuses_uncommitted_files(repo: Path, tools: list[list[str]]) -> None:
    (repo / "stray.txt").write_text("x")
    with pytest.raises(release.ReleaseError, match="uncommitted"):
        prepare(repo)


def test_prepare_refuses_when_behind_the_remote(repo: Path, tools: list[list[str]]) -> None:
    git(repo, "commit", "--quiet", "--allow-empty", "-m", "fix: elsewhere")
    push(repo)
    git(repo, "reset", "--quiet", "--hard", "HEAD~1")
    with pytest.raises(release.ReleaseError, match="behind"):
        prepare(repo)


@pytest.mark.parametrize("where", ["local", "remote"])
def test_prepare_refuses_an_existing_tag(repo: Path, tools: list[list[str]], where: str) -> None:
    git(repo, "tag", "v0.1.0")
    if where == "remote":
        git(repo, "push", "--quiet", "origin", "v0.1.0")
        git(repo, "tag", "-d", "v0.1.0")
    with pytest.raises(release.ReleaseError, match="already exists"):
        prepare(repo)


def test_a_failing_step_leaves_the_clone_as_it_was(
    repo: Path, tools: list[list[str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = release.tool

    def failing(where: Path, *command: str) -> str:
        if "changelog" in command:
            raise release.ReleaseError("boom")
        return fake(where, *command)

    monkeypatch.setattr(release, "tool", failing)
    with pytest.raises(release.ReleaseError, match="boom"):
        prepare(repo)
    assert git(repo, "status", "--porcelain") == ""
    assert set(release.current_versions(repo).values()) == {"0.0.0"}


def test_tag_creates_an_annotated_tag_and_pushes_nothing(
    repo: Path, tools: list[list[str]]
) -> None:
    prepare(repo)
    push(repo)
    assert release.tag(repo, ask=lambda _: "0.1.0") == "v0.1.0"
    assert git(repo, "cat-file", "-t", "v0.1.0") == "tag"
    assert git(repo, "ls-remote", "--tags", "origin") == ""
    with pytest.raises(release.ReleaseError, match="already exists"):
        release.tag(repo, ask=lambda _: "0.1.0")


def test_tag_refuses_before_the_release_commit_is_pushed(
    repo: Path, tools: list[list[str]]
) -> None:
    prepare(repo)
    with pytest.raises(release.ReleaseError, match="origin/main"):
        release.tag(repo, ask=lambda _: "0.1.0")


def test_tag_refuses_another_commit(repo: Path, tools: list[list[str]]) -> None:
    with pytest.raises(release.ReleaseError, match="not a release commit"):
        release.tag(repo, ask=lambda _: "0.0.0")


def test_tag_refuses_a_wrong_confirmation(repo: Path, tools: list[list[str]]) -> None:
    prepare(repo)
    push(repo)
    with pytest.raises(release.ReleaseError, match="not confirmed"):
        release.tag(repo, ask=lambda _: "yes")
    assert git(repo, "tag") == ""


@pytest.mark.parametrize(("tag", "fragment"), [("0.1.0", "vX.Y.Z"), ("v0.2.0", "pyproject.toml")])
def test_check_tag_refuses_a_tag_that_does_not_match(
    repo: Path, tools: list[list[str]], tag: str, fragment: str
) -> None:
    prepare(repo)
    with pytest.raises(release.ReleaseError, match=fragment):
        release.check_tag(repo, tag)


def test_check_tag_needs_a_changelog_section(repo: Path) -> None:
    write_versions(repo, "0.3.0")
    with pytest.raises(release.ReleaseError, match="CHANGELOG"):
        release.check_tag(repo, "v0.3.0")


def test_command_line(
    repo: Path, tools: list[list[str]], capsys: pytest.CaptureFixture[str]
) -> None:
    where = ["--repo", str(repo)]
    assert release.main([*where, "prepare", "--summary", "One.", "--why", "Two."]) == 0
    assert "git push origin main" in capsys.readouterr().out
    assert release.main([*where, "check-tag", "v0.1.0"]) == 0
    capsys.readouterr()
    assert release.main([*where, "notes", "v0.1.0"]) == 0
    assert capsys.readouterr().out.startswith("### Feat")
    assert release.main([*where, "tag"]) == 1
    assert "release:" in capsys.readouterr().err


def test_command_line_tag(
    repo: Path,
    tools: list[list[str]],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    prepare(repo)
    push(repo)
    monkeypatch.setattr("builtins.input", lambda _: "0.1.0")
    assert release.main(["--repo", str(repo), "tag"]) == 0
    assert "git push origin v0.1.0" in capsys.readouterr().out


def test_tool_reports_a_failing_command(tmp_path: Path) -> None:
    with pytest.raises(release.ReleaseError, match="failed"):
        release.tool(tmp_path, "git", "not-a-command")
