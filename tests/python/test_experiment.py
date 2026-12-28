"""The experiment records, with a fake benchmark: no model, no network."""

from __future__ import annotations

import json
from pathlib import Path

import benchmark
import experiment
import pytest

ASKED = ["--question", "Is it | better?", "--hypothesis", "Yes."]


def report(*statuses: str, model: str = "m/x") -> dict[str, object]:
    tasks = [
        {"task": "t", "kind": "neutral", "config": "bare", "status": status,
         "passed": status == "pass", "seconds": 1.0, "cost": 0.0, "input_tokens": 1,
         "output_tokens": 1, "note": "boom in /Users/someone/x.py: no"}
        for status in statuses
    ]  # fmt: skip
    return {"model": model, "date": "2026-01-02", "commit": "abc-dirty", "tasks": tasks}


@pytest.fixture
def root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    folder = tmp_path / "experiments"
    monkeypatch.setattr(experiment, "EXPERIMENTS", folder)
    monkeypatch.setattr(experiment, "KEPT", tmp_path / "kept")
    monkeypatch.setattr(benchmark, "git_commit", lambda: "abc")
    return folder


def fake_benchmark(monkeypatch: pytest.MonkeyPatch, result: dict[str, object]) -> list[str]:
    seen: list[str] = []

    def main(argv: list[str]) -> int:
        seen.extend(argv)
        Path(argv[argv.index("--out") + 1]).write_text(json.dumps(result), encoding="utf-8")
        return 1

    monkeypatch.setattr(benchmark, "main", main)
    return seen


def test_a_run_is_recorded(root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    seen = fake_benchmark(monkeypatch, report("pass", "fail", "infra"))
    assert experiment.main(["run", "first", *ASKED, "--", "--model", "m/x"]) == 0
    (folder,) = [p for p in root.iterdir() if p.is_dir()]
    assert seen[:2] == ["--model", "m/x"]
    assert seen[-1].endswith(folder.name)
    saved = json.loads((folder / "results.json").read_text(encoding="utf-8"))
    # The commit of the start, not the one dirtied by the record.
    assert saved["commit"] == "abc"
    assert saved["tasks"][0]["note"] == "boom in <path>: no"
    assert "| bare | 1/2 |" in (folder / "report.md").read_text(encoding="utf-8")
    index = (root / "README.md").read_text(encoding="utf-8")
    assert "| m/x | bare 1/2 | Is it \\| better? | Open |" in index
    assert experiment.main(["index", "--check"]) == 0


def test_a_conclusion_reaches_the_index(root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_benchmark(monkeypatch, report("pass"))
    experiment.main(["run", "first", *ASKED, "--", "--model", "m/x"])
    (record,) = root.glob("*/record.md")
    text = record.read_text(encoding="utf-8")
    written = text.replace(experiment.EMPTY, "Yes, on\none task.\n\nMore detail.", 1)
    record.write_text(written, encoding="utf-8")
    assert experiment.main(["index", "--check"]) == 1
    assert experiment.main(["index"]) == 0
    assert "| Yes, on one task. |" in (root / "README.md").read_text(encoding="utf-8")


def test_a_machine_path_is_reported(
    root: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    result = tmp_path / "old.json"
    result.write_text(json.dumps(report()), encoding="utf-8")
    assert experiment.main(["import", "old", str(result), *ASKED]) == 0
    record = root / "2026-01-02-old" / "record.md"
    record.write_text(record.read_text(encoding="utf-8") + "C:\\Users\\a\n", encoding="utf-8")
    assert experiment.main(["index", "--check"]) == 1
    assert "machine path in" in capsys.readouterr().err


@pytest.mark.parametrize(
    "argv",
    [
        ["run", "Bad Name", *ASKED],
        ["run", "first", "--question", " ", "--hypothesis", "x"],
        ["run", "first", *ASKED, "--", "--out", "x.json"],
    ],
)
def test_refused(root: Path, argv: list[str]) -> None:
    with pytest.raises(SystemExit):
        experiment.main(argv)
    assert not root.exists()


def test_an_experiment_is_not_overwritten(root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_benchmark(monkeypatch, report("pass"))
    experiment.main(["run", "first", *ASKED, "--", "--model", "m/x"])
    with pytest.raises(SystemExit):
        experiment.main(["run", "first", *ASKED, "--", "--model", "m/x"])


def test_a_refused_benchmark_leaves_nothing(root: Path) -> None:
    with pytest.raises(SystemExit):
        experiment.main(["run", "first", *ASKED, "--", "--task", "none"])
    assert list(root.iterdir()) == []


def test_the_versioned_records_are_in_order() -> None:
    assert experiment.problems(experiment.ROOT / "bench" / "experiments") == []
