"""The skill-creator script: create in quarantine, check, try with and without, report."""

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "skills" / "skill-creator" / "creator.py"
DESCRIPTION = "Write release notes: short and plain. Use when the user asks for release notes."


def load() -> Any:
    spec = importlib.util.spec_from_file_location("skill_creator", SCRIPT)
    assert spec, SCRIPT
    assert spec.loader, SCRIPT
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    return tmp_path


def skill(folder: Path, name: str, description: str = DESCRIPTION, body: str = "Do it.") -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    text = f"---\nname: {name}\ndescription: {json.dumps(description)}\n---\n\n{body}\n"
    (folder / "SKILL.md").write_text(text, encoding="utf-8")
    return folder


def test_new_writes_into_the_quarantine_only(home: Path) -> None:
    creator = load()
    assert creator.main(["new", "release-notes", DESCRIPTION]) == 0
    folder = home / ".agents" / "skills-quarantine" / "release-notes"
    text = (folder / "SKILL.md").read_text(encoding="utf-8")
    assert text.startswith("---\nname: release-notes\ndescription: ")
    assert not (home / ".agents" / "skills").exists()
    assert creator.main(["new", "release-notes", DESCRIPTION]) == 1  # never overwritten
    assert creator.main(["check", str(folder)]) == 1  # the TODO is left to fill


@pytest.mark.parametrize("name", ["Bad_Name", "-a", "a--b", "a" * 65, "../x"])
def test_new_refuses_a_name_pi_would_not_load(home: Path, name: str) -> None:
    assert load().main(["new", "--", name, DESCRIPTION]) == 1
    assert not list(home.rglob("SKILL.md"))


def test_a_good_skill_passes(home: Path, capsys: pytest.CaptureFixture[str]) -> None:
    folder = skill(home / "release-notes", "release-notes", body="Run `scripts/notes.py`.")
    (folder / "scripts").mkdir()
    (folder / "scripts" / "notes.py").write_text("print()\n", encoding="utf-8")
    assert load().main(["check", str(folder)]) == 0
    assert "warning:" not in capsys.readouterr().out


@pytest.mark.parametrize(
    ("frontmatter", "body", "reason"),
    [
        ("name: other\ndescription: x. Use when y.", "b", "folder"),
        ("name: s", "b", "no description"),
        ("name: s\ndescription: " + "x" * 1025, "b", "1024"),
        ("name: s\ndescription: Notes: short. Use when y.", "b", "quote"),
        ("name: s\ndescription: >", "b", "one line"),
        ("name: s\ndescription: x. Use when y.", "Read `references/none.md`.", "none.md"),
        ("name: s\ndescription: x. Use when y.", "Run `<skill folder>/go.sh`.", "go.sh"),
        ("name: s\ndescription: x. Use when y.", "TODO: write this", "TODO"),
    ],
)
def test_what_would_not_work_is_an_error(
    home: Path, capsys: pytest.CaptureFixture[str], frontmatter: str, body: str, reason: str
) -> None:
    folder = home / "s"
    folder.mkdir()
    (folder / "SKILL.md").write_text(f"---\n{frontmatter}\n---\n{body}\n", encoding="utf-8")
    assert load().main(["check", str(folder)]) == 1
    assert reason in capsys.readouterr().out


def test_weak_points_are_warnings(home: Path, capsys: pytest.CaptureFixture[str]) -> None:
    folder = skill(home / "s", "s", "Notes " * 60, "line\n" * 600)
    assert load().main(["check", str(folder)]) == 0
    out = capsys.readouterr().out
    for expected in ("when to use", "long description", "long instructions"):
        assert expected in out, out


FAKE_PI = """
import sys, pathlib
prompt = sys.stdin.read()
if prompt.startswith("/skill:release-notes "):
    pathlib.Path("NOTES.md").write_text("x")
    print("<b>Highlights</b>")
else:
    print("plain")
"""


def approved(home: Path, blocked: bool = False) -> None:
    folder = skill(home / ".agents" / "skills" / "release-notes", "release-notes")
    entry = {"hash": "h", "blocked": blocked, "date": "2026-01-01"}
    register = home / ".agents" / "skill-gate.json"
    register.write_text(json.dumps({str(folder): entry}), encoding="utf-8")


def trial(home: Path, monkeypatch: pytest.MonkeyPatch, cases: object) -> int:
    fake = home / "fake_pi.py"
    fake.write_text(FAKE_PI, encoding="utf-8")
    monkeypatch.setenv("SKILL_CREATOR_PI", str(fake))
    monkeypatch.chdir(home)
    (home / "cases.json").write_text(json.dumps(cases), encoding="utf-8")
    code: int = load().main(["try", "release-notes", "cases.json"])
    return code


CASES = [{"prompt": "notes please", "expect": ["Highlights"], "files": ["NOTES.md"]}]


def test_a_trial_runs_with_and_without_the_skill_and_reports(
    home: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    approved(home)
    assert trial(home, monkeypatch, CASES) == 0
    assert "with the skill 1/1, without it 0/1" in capsys.readouterr().out
    report = (home / "artifacts" / "skill-release-notes-report.html").read_text(encoding="utf-8")
    assert "&lt;b&gt;Highlights" in report
    assert "<b>Highlights" not in report
    assert not (home / "NOTES.md").exists()  # each run has its own folder


@pytest.mark.parametrize(("blocked", "installed"), [(True, True), (False, False)])
def test_a_skill_the_gate_has_not_approved_is_never_run(
    home: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    blocked: bool,
    installed: bool,
) -> None:
    if installed:
        approved(home, blocked)
    assert trial(home, monkeypatch, CASES) == 1
    assert "/skill-gate release-notes" in capsys.readouterr().err
    assert not (home / "artifacts").exists()


@pytest.mark.parametrize("cases", [[], [{"prompt": "x"}], [{"expect": ["y"]}], {}])
def test_a_case_must_say_what_to_ask_and_what_to_expect(
    home: Path, monkeypatch: pytest.MonkeyPatch, cases: object
) -> None:
    approved(home)
    assert trial(home, monkeypatch, cases) == 1


@pytest.mark.parametrize(
    "description",
    [
        "Writes notes. Use this whenever the user asks for notes.",
        "Writes notes. Use it when asked for notes.",
        "Writes notes whenever the user asks.",
    ],
)
def test_other_ways_to_say_when_are_accepted(
    home: Path, capsys: pytest.CaptureFixture[str], description: str
) -> None:
    assert load().main(["check", str(skill(home / "s", "s", description))]) == 0
    assert "warning:" not in capsys.readouterr().out


def test_a_case_can_start_from_a_copy_of_a_project_folder(
    home: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    approved(home)
    (home / "fixture" / ".git").mkdir(parents=True)
    (home / "fixture" / ".git" / "HEAD").write_text("ref", encoding="utf-8")
    (home / "fixture" / "NOTES.md").write_text("old", encoding="utf-8")
    # NOTES.md was already there: only the run that rewrites it counts.
    case = {"prompt": "x", "from": "fixture", "files": ["NOTES.md"]}
    assert trial(home, monkeypatch, [case]) == 0
    assert "with the skill 1/1, without it 0/1" in capsys.readouterr().out
    assert (home / "fixture" / "NOTES.md").read_text(encoding="utf-8") == "old"


@pytest.mark.parametrize("secret", [".env", "sub/server.key", "auth.json", "id_rsa"])
def test_a_folder_holding_a_secret_is_not_copied(
    home: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    secret: str,
) -> None:
    approved(home)
    (home / "fixture" / "sub").mkdir(parents=True)
    (home / "fixture" / secret).write_text("s", encoding="utf-8")
    assert trial(home, monkeypatch, [{"prompt": "x", "from": "fixture", "expect": ["a"]}]) == 1
    assert Path(secret).name in capsys.readouterr().err


@pytest.mark.parametrize("source", ["..", "/", "missing"])
def test_only_a_folder_inside_the_project_is_copied(
    home: Path, monkeypatch: pytest.MonkeyPatch, source: str
) -> None:
    approved(home)
    assert trial(home, monkeypatch, [{"prompt": "x", "from": source, "expect": ["a"]}]) == 1
