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
import platform
import random
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import benchmark_config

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
    def kind(self) -> str:
        path = self.folder / "kind"
        return path.read_text(encoding="utf-8").strip() if path.is_file() else ""

    @property
    def prompt(self) -> str:
        return (self.folder / "prompt.md").read_text(encoding="utf-8").strip()


@dataclass
class Result:
    task: str
    passed: bool
    seconds: float
    cost: float
    input_tokens: int | None
    output_tokens: int | None
    note: str
    status: str
    attempts: int = 1
    config: str = ""
    kind: str = ""
    turns: int | None = None
    tool_calls: int | None = None
    blocked: int | None = None
    verify_rounds: int | None = None
    cache_read_tokens: int | None = None
    cache_write_tokens: int | None = None


@dataclass
class Events:
    """What the JSON events of one run say. A count stays None when nothing could tell it."""

    cost: float = 0.0
    input_tokens: int | None = None
    output_tokens: int | None = None
    cache_read_tokens: int | None = None
    cache_write_tokens: int | None = None
    turns: int | None = None
    tool_calls: int | None = None
    blocked: int | None = None
    verify_rounds: int | None = None
    error: str = ""
    answered: bool = False


def load_tasks(folder: Path) -> list[Task]:
    # Absolute: the check runs from inside the project.
    folders = sorted(folder.resolve().iterdir())
    return [Task(p.name, p) for p in folders if (p / "prompt.md").is_file()]


def check_environment() -> dict[str, str]:
    """The check runs code the model wrote: give it no key."""
    return {k: v for k, v in os.environ.items() if not SECRET_VARIABLE.search(k)}


def read_events(output: str) -> Events:
    """Usage, effort and the last error of a `pi --mode json` run (docs/verification.md)."""
    events = Events()
    for line in output.splitlines():
        try:
            record = json.loads(line)
        except ValueError:
            continue
        kind = record.get("type")
        if kind == "session":
            events.turns = events.tool_calls = events.blocked = events.verify_rounds = 0
        elif kind == "turn_end":
            events.turns = (events.turns or 0) + 1
            events.tool_calls = (events.tool_calls or 0) + len(record.get("toolResults") or [])
        elif kind == "entry_appended":
            entry = record.get("entry") or {}
            sent_back = "checks failed (attempt" in str(entry.get("content"))
            if entry.get("customType") == "verify" and sent_back:
                events.verify_rounds = (events.verify_rounds or 0) + 1
        elif kind == "message_end":
            read_message(record.get("message") or {}, events)
    return events


def read_message(message: dict[str, Any], events: Events) -> None:
    role = message.get("role")
    if role == "toolResult" and message.get("isError"):
        texts = [str(part.get("text", "")) for part in message.get("content") or []]
        if any(text.startswith("guard:") for text in texts):
            events.blocked = (events.blocked or 0) + 1
    if role != "assistant":
        return
    events.answered = True
    usage = message.get("usage") or {}
    events.cost += float((usage.get("cost") or {}).get("total") or 0)
    for field, key in (
        ("input_tokens", "input"),
        ("output_tokens", "output"),
        ("cache_read_tokens", "cacheRead"),
        ("cache_write_tokens", "cacheWrite"),
    ):
        if key in usage:
            setattr(events, field, (getattr(events, field) or 0) + int(usage[key]))
    failed = message.get("stopReason") in ("error", "aborted", "length")
    events.error = str(message.get("errorMessage") or message["stopReason"]) if failed else ""


def make_result(task: str, status: str, seconds: float, note: str, events: Events) -> Result:
    counts = {k: v for k, v in asdict(events).items() if k not in ("error", "answered")}
    return Result(task=task, passed=status == "pass", seconds=seconds, note=note,
                  status=status, **counts)  # fmt: skip


def keep_run(folder: Path, work: Path, output: str) -> None:
    """Keep what the agent wrote and said, to explain a result later. Never versioned.

    The files go in an archive: loose, the checks of this repository would read them.
    """
    folder.mkdir(parents=True)
    skipped = {".git", ".venv", "__pycache__", ".ruff_cache", ".mypy_cache", ".pytest_cache"}
    with tarfile.open(folder / "project.tar.gz", "w:gz") as archive:
        archive.add(work, "project", filter=lambda i: None if Path(i.name).name in skipped else i)
    # Each delta is repeated whole in message_end.
    lines = [x for x in output.splitlines() if not x.startswith('{"type":"message_update"')]
    (folder / "events.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_task(
    task: Task,
    agent: list[str],
    model: str,
    timeout: float,
    env: dict[str, str] | None = None,
    keep: Path | None = None,
) -> Result:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        work = Path(tmp).resolve() / "project"
        shutil.copytree(task.folder / "files", work)
        subprocess.run(["git", "init", "-q", str(work)], check=True, timeout=60)  # noqa: S603, S607
        command = [*agent, "--mode", "json", "--no-session", "--model", model, "-p", task.prompt]
        started = time.monotonic()
        try:
            done = subprocess.run(  # noqa: S603 - the agent the user asked to benchmark
                command, cwd=work, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                text=True,
                encoding="utf-8", errors="replace", timeout=timeout,
            )  # fmt: skip
        except subprocess.TimeoutExpired as expired:
            seconds = time.monotonic() - started
            partial = expired.stdout or ""
            if isinstance(partial, bytes):
                partial = partial.decode("utf-8", errors="replace")
            note = f"timeout after {timeout:g}s"
            if keep:
                keep_run(keep, work, partial)
            return make_result(task.name, "timeout", seconds, note, read_events(partial))
        seconds = time.monotonic() - started
        events = read_events(done.stdout)
        if keep:
            # Before the check, which may write in the project.
            keep_run(keep, work, done.stdout)
        error = events.error
        if done.returncode:
            error = error or f"exit {done.returncode}: {done.stderr.strip()[-200:]}"
        status = "fail"
        if error:
            # A run that never got an answer and failed is a setup or provider problem.
            never_started = done.returncode != 0 and not events.answered
            if never_started or INFRA_ERROR.search(error):
                status = "infra"
        else:
            passed, error = run_check(task, work)
            status = "pass" if passed else "fail"
        return make_result(task.name, status, seconds, error, events)


def run_with_retries(
    task: Task,
    agent: list[str],
    model: str,
    timeout: float,
    retries: int,
    wait: float,
    env: dict[str, str] | None = None,
    keep: Path | None = None,
) -> Result:
    """Run again after a provider error; the cost of every attempt is kept."""
    spent = 0.0
    for attempt in range(1, retries + 2):
        folder = keep / f"attempt-{attempt}" if keep else None
        result = run_task(task, agent, model, timeout, env, folder)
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


def git_commit() -> str:
    """The harness commit, marked when files differ from it."""
    git = ["git", "-C", str(ROOT)]
    head = subprocess.run(  # noqa: S603
        [*git, "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=60
    ).stdout.strip()
    changed = subprocess.run(  # noqa: S603
        [*git, "status", "--porcelain"], capture_output=True, text=True, timeout=60
    ).stdout.strip()
    return f"{head}-dirty" if changed else head


def pi_version(agent: list[str], isolated: bool) -> str:
    """Asked in an empty agent folder when the run is isolated: not even yours is read."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        home = Path(tmp).resolve()
        env = benchmark_config.environment(home, home / "agent") if isolated else None
        done = subprocess.run(  # noqa: S603 - the agent the user asked to benchmark
            [*agent, "--version"],
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=60,
        )
    return done.stdout.strip()


def run_all(
    args: argparse.Namespace,
    agent: list[str],
    runs: list[tuple[str, Task]],
    root: Path,
    parser: argparse.ArgumentParser,
) -> list[Result]:
    templates: dict[str, Path] = {}
    if args.config:
        limits = benchmark_config.Limits(args.context_window, args.max_tokens)
        benchmark_config.warm_cache(list({t.folder for _, t in runs}), root)
        for config in args.config:
            try:
                templates[config] = benchmark_config.build_template(
                    config, root, agent, args.model, limits
                )
            except ValueError as error:
                parser.error(str(error))

    results: list[Result] = []
    for number, (config, task) in enumerate(runs):
        spent = sum(r.cost for r in results)
        if args.max_cost is not None and spent > args.max_cost:
            print(f"budget reached ({spent:.4f} USD): stopping")
            break
        env, command = None, agent
        if config:
            env = benchmark_config.run_environment(templates[config], number)
            command = [*agent, "--approve", "--no-mcp", "--thinking", args.thinking]
        keep = args.keep / f"{number:03d}-{config or 'own'}-{task.name}" if args.keep else None
        result = run_with_retries(
            task, command, args.model, args.timeout, args.retries, args.retry_wait, env, keep
        )
        result.config, result.kind = config, task.kind
        results.append(result)
        state = "pass" if result.passed else result.status.upper()
        line = (
            f"{state:<7} {config:<8}{task.name:<20} {result.seconds:6.1f}s  {result.cost:.4f} USD"
        )
        print(f"{line}  {result.note}".rstrip(), flush=True)
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--model", required=True, help="provider/id, as for pi --model")
    parser.add_argument("--task", action="append", help="run only this task (repeatable)")
    parser.add_argument("--repeat", type=int, default=1, help="runs per task")
    parser.add_argument("--timeout", type=float, default=600, help="seconds per task")
    parser.add_argument(
        "--config",
        action="append",
        choices=benchmark_config.CONFIGS,
        help="run in an isolated configuration (repeatable); default: your own",
    )
    parser.add_argument("--tasks-dir", type=Path, default=TASKS_DIR)
    parser.add_argument("--thinking", default="off", help="with --config")
    parser.add_argument("--context-window", type=int, default=32768, help="local models")
    parser.add_argument("--max-tokens", type=int, default=8000, help="with --config")
    parser.add_argument("--seed", type=int, default=0, help="order of the runs with --config")
    parser.add_argument("--retries", type=int, default=2, help="after a provider error")
    parser.add_argument("--retry-wait", type=float, default=30, help="seconds between retries")
    parser.add_argument("--max-cost", type=float, help="stop before the next task above this")
    parser.add_argument("--pi", default="pi", help="command that runs the agent")
    parser.add_argument("--out", type=Path, help="write the results as JSON")
    parser.add_argument("--keep", type=Path, help="keep each run's files and events here")
    args = parser.parse_args(argv)

    tasks = load_tasks(args.tasks_dir)
    unknown = set(args.task or []) - {t.name for t in tasks}
    if unknown:
        parser.error(f"unknown task: {', '.join(sorted(unknown))}")
    tasks = [t for t in tasks if not args.task or t.name in args.task]
    agent = shlex.split(args.pi)
    agent[0] = shutil.which(agent[0]) or agent[0]
    configs = args.config or [""]
    runs = [(c, t) for c in configs for t in tasks for _ in range(args.repeat)]
    if args.config:
        # Shuffled, so that a slow hour of the machine or provider does not hit one side only.
        random.Random(args.seed).shuffle(runs)  # noqa: S311

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        results = run_all(args, agent, runs, Path(tmp).resolve(), parser)

    passed = sum(r.passed for r in results)
    infra = sum(r.status == "infra" for r in results)
    report = {
        "model": args.model,
        "thinking": args.thinking if args.config else "",
        "context_window": args.context_window if args.config else None,
        "max_tokens": args.max_tokens if args.config else None,
        "timeout": args.timeout,
        "seed": args.seed,
        "commit": git_commit(),
        "pi": pi_version(agent, bool(args.config)),
        "system": f"{platform.system()} {platform.release()} {platform.machine()}",
        "date": time.strftime("%Y-%m-%d"),
        "run": len(results),
        "not_run": len(runs) - len(results),
        "passed": passed,
        "infra": infra,
        "seconds": round(sum(r.seconds for r in results), 1),
        "cost": sum(r.cost for r in results),
        "tasks": [asdict(r) for r in results],
    }
    summary = f"{passed}/{len(runs)} passed, {infra} provider errors"
    print(f"{summary}, {report['seconds']}s, {report['cost']:.4f} USD")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return 0 if passed == len(runs) else 1


if __name__ == "__main__":
    sys.exit(main())
