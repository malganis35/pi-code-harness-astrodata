"""The benchmark report, from fixed records."""

from __future__ import annotations

import json
from pathlib import Path

import benchmark_report
import pytest


def run(config: str, status: str, seconds: float = 10.0) -> dict[str, object]:
    return {"task": "t", "kind": "neutral", "config": config, "status": status,
            "seconds": seconds, "cost": 0.0, "input_tokens": 100, "output_tokens": 10,
            "turns": 2, "blocked": None, "verify_rounds": 0}  # fmt: skip


def save(path: Path, tasks: list[dict[str, object]], **context: object) -> Path:
    path.write_text(json.dumps({"model": "m", "date": "2026-01-01", **context, "tasks": tasks}))
    return path


def test_wilson() -> None:
    low, high = benchmark_report.wilson(14, 20)
    assert (round(low, 2), round(high, 2)) == (0.48, 0.85)
    assert benchmark_report.wilson(0, 0) == (0.0, 1.0)


def test_report_and_csv(tmp_path: Path) -> None:
    tasks = [run("bare", "fail") for _ in range(10)] + [run("harness", "pass") for _ in range(10)]
    tasks += [run("harness", "infra"), run("bare", "timeout", 600)]
    path = save(tmp_path / "a.json", tasks)
    out, table = tmp_path / "report.md", tmp_path / "table.csv"
    assert benchmark_report.main([str(path), "--out", str(out), "--csv", str(table)]) == 0
    report = out.read_text(encoding="utf-8")
    assert "| task | t | bare | 0/11 |" in report
    assert "| task | t | harness | 10/10 | 72% to 100% | 1 |" in report
    assert "| all tasks | higher with the harness |" in report
    assert "| t | bare | 10 (10-600) | 110 (110-110) |" in report
    assert str(tmp_path) not in report
    assert table.read_text(encoding="utf-8").startswith("level,name,config,passed,runs")


@pytest.mark.parametrize(
    ("bare", "harness", "expected"),
    [((5, 10), (7, 10), "not shown"), ((10, 10), (0, 10), "lower with the harness"),
     ((0, 0), (9, 9), "not shown")],
)  # fmt: skip
def test_verdict(bare: tuple[int, int], harness: tuple[int, int], expected: str) -> None:
    def side(passed: int, runs: int) -> dict[str, object]:
        low, high = benchmark_report.wilson(passed, runs)
        return {"runs": runs, "low": low, "high": high}

    assert benchmark_report.verdict(side(*bare), side(*harness)) == expected


def test_the_variants_are_compared_with_the_one_without_verify(tmp_path: Path) -> None:
    tasks = [run("harness-no-verify", "pass") for _ in range(10)]
    tasks += [run("harness", "fail") for _ in range(10)]
    out = tmp_path / "report.md"
    benchmark_report.main([str(save(tmp_path / "a.json", tasks)), "--out", str(out)])
    assert "| t | harness: lower than harness-no-verify |" in out.read_text(encoding="utf-8")


def test_one_configuration_has_no_comparison(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    benchmark_report.main([str(save(tmp_path / "a.json", [run("bare", "pass")]))])
    assert "Is there a difference" not in capsys.readouterr().out


def test_results_that_cannot_be_compared(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    first = save(tmp_path / "a.json", [run("bare", "pass")])
    second = save(tmp_path / "b.json", [run("harness", "pass")], model="other")
    with pytest.raises(SystemExit):
        benchmark_report.main([str(first), str(second)])
    assert "model differs" in capsys.readouterr().err
    with pytest.raises(SystemExit):
        benchmark_report.main([str(save(tmp_path / "c.json", []))])
