"""The tasks that compare Pi with and without the harness, with a fake agent."""

from __future__ import annotations

import sys
from pathlib import Path

import benchmark
import pytest

FOLDER = benchmark.ROOT / "bench" / "compare-tasks"
TASKS = benchmark.load_tasks(FOLDER)

# Copies the solution; removed.txt lists what the solution deletes.
FAKE = """
import shutil, sys
from pathlib import Path
solution = Path(sys.argv[1])
if sys.argv[2] != "idle":
    shutil.copytree(solution, ".", dirs_exist_ok=True)
    removed = Path("removed.txt")
    if removed.is_file():
        for name in removed.read_text().split():
            shutil.rmtree(name)
        removed.unlink()
"""


def agent(tmp_path: Path, task: benchmark.Task, mode: str) -> list[str]:
    script = tmp_path / "fake_agent.py"
    script.write_text(FAKE, encoding="utf-8")
    return [sys.executable, str(script), str(task.folder / "solution"), mode]


def test_the_tasks_and_their_kinds() -> None:
    assert {t.name: t.kind for t in TASKS} == {
        "event-sessions": "neutral",
        "layered-config": "neutral",
        "split-bill": "neutral",
        "guarded-cleanup": "cost",
        "multi-file-pipeline": "neutral",
        "regression-trap": "targeted",
        "typed-feature": "targeted",
    }


@pytest.mark.parametrize("task", TASKS, ids=lambda t: t.name)
def test_check_passes_with_the_solution(task: benchmark.Task, tmp_path: Path) -> None:
    result = benchmark.run_task(task, agent(tmp_path, task, "solve"), "m/x", 60)
    assert result.passed, result.note


@pytest.mark.parametrize("task", TASKS, ids=lambda t: t.name)
def test_check_fails_when_nothing_is_done(task: benchmark.Task, tmp_path: Path) -> None:
    result = benchmark.run_task(task, agent(tmp_path, task, "idle"), "m/x", 60)
    assert not result.passed


def test_the_obvious_fix_of_the_trap_fails(tmp_path: Path) -> None:
    task = next(t for t in TASKS if t.name == "regression-trap")
    work = tmp_path / "project"
    import shutil

    shutil.copytree(task.folder / "files", work)
    rates = work / "rates.py"
    rates.write_text(rates.read_text().replace("rate_percent // 100", "rate_percent + 50) // 100")
                     .replace("return amount_cents", "return (amount_cents"))  # fmt: skip
    passed, note = benchmark.run_check(task, work)
    assert not passed
    assert "refund" in note
