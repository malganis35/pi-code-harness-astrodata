"""End-to-end tests of each script's command line, inside throwaway Git repositories."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import check_coverage_floor as cf
import check_journal as cj
import check_json as cjson
import check_links as cl
import pytest

HEADER = (
    "| ID | Date | Step | What changed (plain words) | Why it matters "
    "| How it was checked | Status |\n"
    "|----|------|------|----------------------------|----------------|--------------------|--------|\n"
)
ROW1 = "| J-001 | 2026-12-25 | 1.1 | A. | B. | C. | Done |\n"
ROW2 = "| J-002 | 2026-12-25 | 1.1 | A. | B. | C. | Done |\n"


def git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
        cwd=repo,
        check=True,
        capture_output=True,
    )


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    git(tmp_path, "init", "-q", "-b", "main")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_journal_main_ok_and_failing(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (repo / "JOURNAL.md").write_text(HEADER + ROW1)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "docs: first [J-001]")
    assert cj.main(["--repo", str(repo)]) == 0
    assert "journal: OK" in capsys.readouterr().out
    (repo / "x.txt").write_text("x")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "docs: no id")
    assert cj.main(["--repo", str(repo)]) == 1
    assert "no [J-NNN]" in capsys.readouterr().err


def test_journal_commit_msg_mode(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (repo / "JOURNAL.md").write_text(HEADER + ROW1)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "docs: first [J-001]")
    (repo / "JOURNAL.md").write_text(HEADER + ROW1 + ROW2)
    git(repo, "add", "-A")
    good = repo / "msg-good"
    good.write_text("# comment\n\ndocs: second [J-002]\n\nbody\n")
    assert cj.main(["--repo", str(repo), "--commit-msg", str(good)]) == 0
    bad = repo / "msg-bad"
    bad.write_text("docs: second without id\n")
    assert cj.main(["--repo", str(repo), "--commit-msg", str(bad)]) == 1
    assert "no [J-NNN]" in capsys.readouterr().err


def test_journal_base_limits_the_range(repo: Path) -> None:
    (repo / "JOURNAL.md").write_text(HEADER + ROW1)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "oops not conventional")
    git(repo, "tag", "base")
    (repo / "JOURNAL.md").write_text(HEADER + ROW1 + ROW2)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "docs: second [J-002]")
    assert cj.main(["--repo", str(repo)]) == 1
    assert cj.main(["--repo", str(repo), "--base", "base"]) == 0


def test_journal_reports_bad_range(repo: Path) -> None:
    (repo / "JOURNAL.md").write_text(HEADER + ROW1)
    assert any("cannot list commits" in p for p in cj.check_history(repo, "no-such-ref"))


def test_json_main(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (repo / "ok.json").write_text("{}")
    assert cjson.main() == 0
    (repo / "bad.json").write_text("{")
    assert cjson.main() == 1
    assert "bad.json" in capsys.readouterr().err


def test_links_main(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (repo / "a.md").write_text("# T\n\n[ok](#t)\n")
    assert cl.main() == 0
    (repo / "b.md").write_text("[bad](missing.md)\n")
    assert cl.main() == 1
    assert "missing.md" in capsys.readouterr().err


def test_floor_get_and_check(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (repo / "coverage-floor.json").write_text(json.dumps({"python": 50, "typescript": 0}))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "chore: floor")
    assert cf.main(["get", "python"]) == 0
    assert capsys.readouterr().out.strip() == "50"
    assert cf.main(["get", "nothing"]) == 1
    assert cf.main(["check"]) == 0
    (repo / "coverage-floor.json").write_text(json.dumps({"python": 40, "typescript": 0}))
    assert cf.main(["check"]) == 1
    assert "lowered" in capsys.readouterr().err
    (repo / "coverage-floor.json").write_text(json.dumps({"python": "high"}))
    assert cf.main(["check"]) == 1


def test_floor_check_without_history_passes(repo: Path) -> None:
    (repo / "coverage-floor.json").write_text(json.dumps({"python": 10}))
    assert cf.main(["check"]) == 0


def test_floor_rejects_non_object(repo: Path) -> None:
    (repo / "coverage-floor.json").write_text("[1]")
    with pytest.raises(SystemExit):
        cf.main(["check"])
