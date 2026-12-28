"""The benchmark runner and its tasks, with fake agents: no model, no network, no cost."""

from __future__ import annotations

import json
import shlex
import sys
import tarfile
from pathlib import Path

import benchmark
import pytest

TASKS = benchmark.load_tasks(benchmark.TASKS_DIR)

FAKE = """
import json, shutil, sys, time
from pathlib import Path
mode, root = sys.argv[1], Path(sys.argv[2])
prompt = sys.argv[sys.argv.index("-p") + 1]
if mode == "sleep":
    time.sleep(60)
if mode == "solve":
    for task in root.iterdir():
        if (task / "prompt.md").read_text(encoding="utf-8").strip() == prompt:
            shutil.copytree(task / "solution", ".", dirs_exist_ok=True)
usage = {"input": 100, "output": 10, "cost": {"total": 0.02}}
message = {"role": "assistant", "content": [], "usage": usage, "stopReason": "stop"}
if mode == "error":
    message["stopReason"], message["errorMessage"] = "error", "model unavailable"
if mode == "limited":
    message["stopReason"], message["errorMessage"] = "error", "429: rate limited upstream"
if mode == "silent":
    sys.exit("Model not found")
print("not json")
print(json.dumps({"type": "message_end", "message": message}))
sys.exit(1 if mode == "crash" else 0)
"""


@pytest.fixture
def agent(tmp_path: Path) -> list[str]:
    script = tmp_path / "fake_agent.py"
    script.write_text(FAKE, encoding="utf-8")
    return [sys.executable, str(script)]


def fake(agent: list[str], mode: str) -> list[str]:
    return [*agent, mode, str(benchmark.TASKS_DIR)]


def test_between_five_and_ten_tasks() -> None:
    assert 5 <= len(TASKS) <= 10


@pytest.mark.parametrize("task", TASKS, ids=lambda t: t.name)
def test_check_passes_with_the_reference_solution(task: benchmark.Task, agent: list[str]) -> None:
    result = benchmark.run_task(task, fake(agent, "solve"), "m/x", 60)
    assert result.passed, result.note


@pytest.mark.parametrize("task", TASKS, ids=lambda t: t.name)
def test_check_fails_when_the_agent_does_nothing(task: benchmark.Task, agent: list[str]) -> None:
    result = benchmark.run_task(task, fake(agent, "idle"), "m/x", 60)
    assert not result.passed


def test_cost_tokens_and_duration_are_recorded(agent: list[str]) -> None:
    result = benchmark.run_task(TASKS[0], fake(agent, "solve"), "m/x", 60)
    assert (result.cost, result.input_tokens, result.output_tokens) == (0.02, 100, 10)
    assert result.seconds > 0


@pytest.mark.parametrize(
    ("mode", "note"), [("crash", "exit 1"), ("error", "model unavailable"), ("sleep", "timeout")]
)
def test_agent_failures_are_failures(agent: list[str], mode: str, note: str) -> None:
    result = benchmark.run_task(TASKS[0], fake(agent, mode), "m/x", 2 if mode == "sleep" else 60)
    assert not result.passed
    assert note in result.note


def run_main(tmp_path: Path, agent: list[str], *extra: str) -> tuple[int, dict[str, object]]:
    out = tmp_path / "out.json"
    command = shlex.join(fake(agent, "solve"))
    code = benchmark.main(["--model", "m/x", "--pi", command, "--out", str(out), *extra])
    return code, json.loads(out.read_text(encoding="utf-8"))


def test_report(tmp_path: Path, agent: list[str], capsys: pytest.CaptureFixture[str]) -> None:
    code, report = run_main(tmp_path, agent, "--task", TASKS[0].name, "--task", TASKS[1].name)
    assert code == 0
    assert report["passed"] == report["run"] == 2
    assert report["cost"] == pytest.approx(0.04)
    assert TASKS[1].name in capsys.readouterr().out


def test_the_budget_stops_further_tasks(tmp_path: Path, agent: list[str]) -> None:
    code, report = run_main(tmp_path, agent, "--max-cost", "0.01")
    assert code == 1
    assert report["run"] == 1
    assert report["not_run"] == len(TASKS) - 1


def test_unknown_task(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        benchmark.main(["--model", "m/x", "--task", "nope"])
    assert "nope" in capsys.readouterr().err


def test_the_check_does_not_get_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "placeholder")
    monkeypatch.setenv("SOME_TOKEN", "placeholder")
    env = benchmark.check_environment()
    assert "OPENROUTER_API_KEY" not in env
    assert "SOME_TOKEN" not in env
    assert "PATH" in env


def test_repeat_runs_each_task_several_times(tmp_path: Path, agent: list[str]) -> None:
    code, report = run_main(tmp_path, agent, "--task", TASKS[0].name, "--repeat", "3")
    assert code == 0
    assert report["passed"] == report["run"] == 3
    assert report["not_run"] == 0


@pytest.mark.parametrize(
    ("mode", "status"),
    [("solve", "pass"), ("idle", "fail"), ("error", "fail"), ("crash", "fail"),
     ("limited", "infra"), ("silent", "infra")],
)  # fmt: skip
def test_status(mode: str, status: str, agent: list[str]) -> None:
    assert benchmark.run_task(TASKS[0], fake(agent, mode), "m/x", 60).status == status


def test_a_provider_error_is_retried_and_counted_apart(
    tmp_path: Path, agent: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "out.json"
    command = shlex.join(fake(agent, "limited"))
    benchmark.main(
        ["--model", "m/x", "--pi", command, "--out", str(out), "--task", TASKS[0].name,
         "--retry-wait", "0"]
    )  # fmt: skip
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["infra"] == 1
    assert report["tasks"][0]["attempts"] == 3
    assert report["cost"] == pytest.approx(0.06)
    assert "1 provider errors" in capsys.readouterr().out


def test_effort_is_read_from_the_events() -> None:
    usage = {"input": 1, "output": 2, "cacheRead": 3, "cacheWrite": 0, "cost": {"total": 0.5}}
    blocked = {"role": "toolResult", "isError": True,
               "content": [{"type": "text", "text": "guard: blocked (x)."}]}  # fmt: skip
    round_ = {"type": "custom_message", "customType": "verify",
              "content": "verify: checks failed (attempt 1 of 3)."}  # fmt: skip
    last = {**round_, "content": "verify: checks still failing after 3 attempts"}
    records = [
        {"type": "session"},
        {"type": "message_end", "message": blocked},
        {"type": "message_end", "message": {"role": "assistant", "usage": usage}},
        {"type": "turn_end", "toolResults": [{}, {}]},
        {"type": "entry_appended", "entry": round_},
        {"type": "entry_appended", "entry": last},
    ]
    events = benchmark.read_events("\n".join(json.dumps(r) for r in records))
    assert (events.turns, events.tool_calls, events.blocked, events.verify_rounds) == (1, 2, 1, 1)
    assert (events.input_tokens, events.output_tokens, events.cache_read_tokens) == (1, 2, 3)
    assert events.cost == 0.5


def test_what_nothing_reports_stays_empty(agent: list[str]) -> None:
    result = benchmark.run_task(TASKS[0], fake(agent, "sleep"), "m/x", 2)
    assert (result.input_tokens, result.turns, result.blocked) == (None, None, None)


def test_a_relative_tasks_folder_is_checked(
    agent: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(benchmark.ROOT)
    task = benchmark.load_tasks(Path("bench/tasks"))[0]
    result = benchmark.run_task(task, fake(agent, "solve"), "m/x", 60)
    assert result.passed, result.note


@pytest.mark.parametrize("mode", ["solve", "sleep"])
def test_a_kept_run_holds_the_project_and_the_events(
    tmp_path: Path, agent: list[str], mode: str
) -> None:
    keep = tmp_path / "kept"
    benchmark.run_task(TASKS[0], fake(agent, mode), "m/x", 5, keep=keep)
    with tarfile.open(keep / "project.tar.gz") as archive:
        names = archive.getnames()
    assert any(name.startswith("project/") for name in names)
    assert not any(".git" in name.split("/") for name in names)
    assert (keep / "events.jsonl").is_file()


def test_message_deltas_are_not_kept(tmp_path: Path) -> None:
    work = tmp_path / "work"
    work.mkdir()
    output = '{"type":"message_update","x":1}\n{"type":"turn_end"}\n'
    benchmark.keep_run(tmp_path / "kept", work, output)
    kept = (tmp_path / "kept" / "events.jsonl").read_text(encoding="utf-8")
    assert kept == '{"type":"turn_end"}\n'


def test_keep_names_one_folder_per_run(tmp_path: Path, agent: list[str]) -> None:
    keep = tmp_path / "kept"
    run_main(tmp_path, agent, "--task", TASKS[0].name, "--repeat", "2", "--keep", str(keep))
    names = sorted(p.parent.name + "/" + p.name for p in keep.glob("*/*"))
    assert names == [f"00{n}-own-{TASKS[0].name}/attempt-1" for n in range(2)]
