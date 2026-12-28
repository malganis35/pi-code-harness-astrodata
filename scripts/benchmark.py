#!/usr/bin/env python3
"""Run small coding tasks with Pi and record success, duration and cost.

Each task is a folder in bench/tasks: prompt.md, files/ (the starting project), check.py
(run from outside the project, so the agent cannot see it) and solution/ (only used by the
tests). A real run calls a model: it costs money unless the model is local, and the agent
runs commands on this machine inside a temporary folder, which is not a sandbox.

Usage: uv run python scripts/benchmark.py --model <provider/id> [--task NAME] [--max-cost USD]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import asdict, dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TASKS_DIR = ROOT / "bench" / "tasks"
SECRET_VARIABLE = re.compile(r"KEY|TOKEN|SECRET|PASSWORD", re.IGNORECASE)
# Errors of the provider or the network: they say nothing about the model or the harness.
INFRA_ERROR = re.compile(
    r"^\W*(?:40[123489]|429|5\d\d)\b|connection error|fetch failed|socket hang up"
    r"|ECONNREFUSED|ECONNRESET|ENOTFOUND|rate.?limit",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Task:
    name: str
    folder: Path

    @property
    def prompt(self) -> str:
        return (self.folder / "prompt.md").read_text(encoding="utf-8").strip()


@dataclass
class Result:
    task: str
    passed: bool
    seconds: float
    cost: float
    input_tokens: int
    output_tokens: int
    note: str
    status: str
    attempts: int = 1


def load_tasks(folder: Path) -> list[Task]:
    return [Task(p.name, p) for p in sorted(folder.iterdir()) if (p / "prompt.md").is_file()]


def check_environment() -> dict[str, str]:
    """The check runs code the model wrote: give it no key."""
    return {k: v for k, v in os.environ.items() if not SECRET_VARIABLE.search(k)}


def read_usage(output: str) -> tuple[float, int, int, str, bool]:
    """Cost, tokens, the last error of a `pi --mode json` run, and whether the model answered."""
    cost, inputs, outputs, error, answered = 0.0, 0, 0, "", False
    for line in output.splitlines():
        try:
            record = json.loads(line)
        except ValueError:
            continue
        message = record.get("message") if record.get("type") == "message_end" else None
        if not message or message.get("role") != "assistant":
            continue
        answered = True
        usage = message.get("usage") or {}
        cost += float((usage.get("cost") or {}).get("total") or 0)
        inputs += int(usage.get("input") or 0)
        outputs += int(usage.get("output") or 0)
        failed = message.get("stopReason") in ("error", "aborted", "length")
        error = str(message.get("errorMessage") or message["stopReason"]) if failed else ""
    return cost, inputs, outputs, error, answered


def run_task(task: Task, agent: list[str], model: str, timeout: float) -> Result:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        work = Path(tmp).resolve() / "project"
        shutil.copytree(task.folder / "files", work)
        subprocess.run(["git", "init", "-q", str(work)], check=True, timeout=60)  # noqa: S603, S607
        command = [*agent, "--mode", "json", "--no-session", "--model", model, "-p", task.prompt]
        started = time.monotonic()
        try:
            done = subprocess.run(  # noqa: S603 - the agent the user asked to benchmark
                command, cwd=work, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=timeout,
            )  # fmt: skip
        except subprocess.TimeoutExpired:
            seconds = time.monotonic() - started
            note = f"timeout after {timeout:g}s"
            return Result(task.name, False, seconds, 0.0, 0, 0, note, "timeout")
        seconds = time.monotonic() - started
        cost, inputs, outputs, error, answered = read_usage(done.stdout)
        if done.returncode:
            error = error or f"exit {done.returncode}: {done.stderr.strip()[-200:]}"
        status = "fail"
        if error:
            # A run that never got an answer and failed is a setup or provider problem.
            never_started = done.returncode != 0 and not answered
            if never_started or INFRA_ERROR.search(error):
                status = "infra"
        else:
            passed, error = run_check(task, work)
            status = "pass" if passed else "fail"
        passed = status == "pass"
        return Result(task.name, passed, seconds, cost, inputs, outputs, error, status)


def run_with_retries(
    task: Task, agent: list[str], model: str, timeout: float, retries: int, wait: float
) -> Result:
    """Run again after a provider error; the cost of every attempt is kept."""
    spent = 0.0
    for attempt in range(1, retries + 2):
        result = run_task(task, agent, model, timeout)
        spent += result.cost
        if result.status != "infra" or attempt > retries:
            break
        time.sleep(wait)
    result.cost, result.attempts = spent, attempt
    return result


def run_check(task: Task, work: Path) -> tuple[bool, str]:
    try:
        done = subprocess.run(  # noqa: S603 - our own check script
            [sys.executable, "-I", str(task.folder / "check.py"), str(work)],
            cwd=work, env=check_environment(), stdin=subprocess.DEVNULL, capture_output=True,
            text=True, errors="replace", timeout=60,
        )  # fmt: skip
    except subprocess.TimeoutExpired:
        return False, "check timed out"
    if done.returncode == 0:
        return True, ""
    lines = done.stderr.strip().splitlines()
    return False, lines[-1][:200] if lines else "check failed"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--model", required=True, help="provider/id, as for pi --model")
    parser.add_argument("--task", action="append", help="run only this task (repeatable)")
    parser.add_argument("--repeat", type=int, default=1, help="runs per task")
    parser.add_argument("--timeout", type=float, default=600, help="seconds per task")
    parser.add_argument("--retries", type=int, default=2, help="after a provider error")
    parser.add_argument("--retry-wait", type=float, default=30, help="seconds between retries")
    parser.add_argument("--max-cost", type=float, help="stop before the next task above this")
    parser.add_argument("--pi", default="pi", help="command that runs the agent")
    parser.add_argument("--out", type=Path, help="write the results as JSON")
    args = parser.parse_args(argv)

    tasks = load_tasks(TASKS_DIR)
    unknown = set(args.task or []) - {t.name for t in tasks}
    if unknown:
        parser.error(f"unknown task: {', '.join(sorted(unknown))}")
    tasks = [t for t in tasks if not args.task or t.name in args.task]
    tasks = [t for t in tasks for _ in range(args.repeat)]
    agent = shlex.split(args.pi)
    agent[0] = shutil.which(agent[0]) or agent[0]

    results: list[Result] = []
    for task in tasks:
        spent = sum(r.cost for r in results)
        if args.max_cost is not None and spent > args.max_cost:
            print(f"budget reached ({spent:.4f} USD): stopping")
            break
        result = run_with_retries(
            task, agent, args.model, args.timeout, args.retries, args.retry_wait
        )
        results.append(result)
        state = "pass" if result.passed else result.status.upper()
        line = f"{state:<7} {task.name:<18} {result.seconds:6.1f}s  {result.cost:.4f} USD"
        print(f"{line}  {result.note}".rstrip(), flush=True)

    passed = sum(r.passed for r in results)
    infra = sum(r.status == "infra" for r in results)
    report = {
        "model": args.model,
        "run": len(results),
        "not_run": len(tasks) - len(results),
        "passed": passed,
        "infra": infra,
        "seconds": round(sum(r.seconds for r in results), 1),
        "cost": sum(r.cost for r in results),
        "tasks": [asdict(r) for r in results],
    }
    summary = f"{passed}/{len(tasks)} passed, {infra} provider errors"
    print(f"{summary}, {report['seconds']}s, {report['cost']:.4f} USD")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return 0 if passed == len(tasks) else 1


if __name__ == "__main__":
    sys.exit(main())
