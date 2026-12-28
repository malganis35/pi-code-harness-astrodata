#!/usr/bin/env python3
"""Record benchmark experiments, so that results and conclusions can be read again later.

Each experiment is a folder of bench/experiments: record.md (question, hypothesis and
conclusion), results.json and report.md. The conclusion is written by a person.

Usage: uv run python scripts/experiment.py run NAME --question TEXT --hypothesis TEXT -- ARGS
       uv run python scripts/experiment.py import NAME RESULT.json --question TEXT ...
       uv run python scripts/experiment.py index [--check]

ARGS are those of scripts/benchmark.py. What each run wrote and said stays, unversioned,
in bench/results/.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import benchmark
import benchmark_report

ROOT = Path(__file__).resolve().parents[1]
EXPERIMENTS = ROOT / "bench" / "experiments"
KEPT = ROOT / "bench" / "results"
EMPTY = "_Not written yet._"
NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
# Folders of one machine: they do not belong in a versioned file.
MACHINE_PATH = re.compile(
    r"(?:(?<![\w.])/(?:Users|home|private|var|tmp|opt)/|\b[A-Za-z]:\\)[^\s'\",:)]*"
)


def clean(value: Any) -> Any:
    if isinstance(value, str):
        return MACHINE_PATH.sub("<path>", value)
    if isinstance(value, list):
        return [clean(item) for item in value]
    if isinstance(value, dict):
        return {key: clean(item) for key, item in value.items()}
    return value


def record(name: str, date: str, question: str, hypothesis: str) -> str:
    sections = [
        ("Question", question),
        ("Hypothesis", hypothesis),
        ("Conclusion", EMPTY),
        ("Limits", EMPTY),
        ("Next", EMPTY),
    ]
    body = "".join(f"\n## {title}\n\n{text}\n" for title, text in sections)
    return f"# {name}\n\nDate: {date}\n\nSee [the numbers](report.md).\n{body}"


def section(text: str, title: str) -> str:
    found = re.search(rf"^## {title}\n(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
    return found[1].strip() if found else ""


def save_results(folder: Path, report: dict[str, Any]) -> None:
    results = folder / "results.json"
    results.write_text(json.dumps(clean(report), indent=2) + "\n", encoding="utf-8")
    runs, context = benchmark_report.load([results])
    text = benchmark_report.markdown(runs, context) if runs else "No run.\n"
    (folder / "report.md").write_text(text, encoding="utf-8")


def passed(results: Path) -> str:
    counts: dict[str, list[bool]] = {}
    for task in json.loads(results.read_text(encoding="utf-8"))["tasks"]:
        if task["status"] != "infra":
            counts.setdefault(task["config"] or "own", []).append(task["passed"])
    return ", ".join(f"{name} {sum(runs)}/{len(runs)}" for name, runs in sorted(counts.items()))


def cell(text: str) -> str:
    return text.replace("|", "\\|")


def index(root: Path) -> str:
    lines = [
        "# Experiments",
        "",
        "Written by `scripts/experiment.py index`: do not edit. See",
        "[the benchmark](../../docs/benchmark.md#experiments).",
        "",
        "| Experiment | Model | Passed | Question | Conclusion |",
        "| --- | --- | --- | --- | --- |",
    ]
    for folder in sorted((p for p in root.iterdir() if p.is_dir()), reverse=True):
        text = (folder / "record.md").read_text(encoding="utf-8")
        results = folder / "results.json"
        model, score = "", "not run"
        if results.is_file():
            model = json.loads(results.read_text(encoding="utf-8"))["model"]
            score = passed(results)
        conclusion = section(text, "Conclusion").split("\n\n")[0].replace("\n", " ")
        answer = "Open" if conclusion in ("", EMPTY) else conclusion
        question = section(text, "Question").replace("\n", " ")
        lines.append(
            f"| [{folder.name}]({folder.name}/record.md) | {model} | {score}"
            f" | {cell(question)} | {cell(answer)} |"
        )
    return "\n".join(lines) + "\n"


def problems(root: Path) -> list[str]:
    found = []
    readme = root / "README.md"
    if not readme.is_file() or readme.read_text(encoding="utf-8") != index(root):
        found.append("the index is out of date: run scripts/experiment.py index")
    found += [
        f"machine path in {path.relative_to(root)}"
        for path in sorted(root.glob("*/*"))
        if MACHINE_PATH.search(path.read_text(encoding="utf-8"))
    ]
    return found


def write_index(root: Path) -> None:
    (root / "README.md").write_text(index(root), encoding="utf-8")


def create(parser: argparse.ArgumentParser, args: argparse.Namespace, date: str) -> Path:
    if not NAME.fullmatch(args.name):
        parser.error("the name takes lowercase letters, digits and dashes")
    if not args.question.strip() or not args.hypothesis.strip():
        parser.error("write the question and the hypothesis: they come before the results")
    folder = EXPERIMENTS / f"{date}-{args.name}"
    if folder.exists():
        parser.error(f"{folder.name} already exists")
    folder.mkdir(parents=True)
    text = record(args.name, date, args.question.strip(), args.hypothesis.strip())
    (folder / "record.md").write_text(clean(text), encoding="utf-8")
    return folder


def run(parser: argparse.ArgumentParser, args: argparse.Namespace, rest: list[str]) -> None:
    if any(word.split("=")[0] in ("--out", "--keep") for word in rest):
        parser.error("--out and --keep are set by the experiment")
    # Before the record is written, which would mark the commit as changed.
    commit = benchmark.git_commit()
    folder = create(parser, args, time.strftime("%Y-%m-%d"))
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        out = Path(tmp) / "results.json"
        try:
            benchmark.main([*rest, "--out", str(out), "--keep", str(KEPT / folder.name)])
        finally:
            # A run refused or stopped leaves no half experiment behind.
            if not out.is_file():
                (folder / "record.md").unlink()
                folder.rmdir()
        save_results(folder, {**json.loads(out.read_text(encoding="utf-8")), "commit": commit})
    write_index(EXPERIMENTS)
    print(f"write the conclusion in bench/experiments/{folder.name}/record.md, then run index")


def main(argv: list[str] | None = None) -> int:
    words = sys.argv[1:] if argv is None else argv
    split = words.index("--") if "--" in words else len(words)
    words, rest = words[:split], words[split + 1 :]

    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("run", "import"):
        sub = commands.add_parser(command)
        sub.add_argument("name")
        if command == "import":
            sub.add_argument("result", type=Path)
        sub.add_argument("--question", required=True)
        sub.add_argument("--hypothesis", required=True)
    commands.add_parser("index").add_argument("--check", action="store_true")
    args = parser.parse_args(words)

    if args.command == "run":
        run(parser, args, rest)
    elif args.command == "import":
        report = json.loads(args.result.read_text(encoding="utf-8"))
        save_results(create(parser, args, report["date"]), report)
        write_index(EXPERIMENTS)
    elif args.check:
        found = problems(EXPERIMENTS)
        for problem in found:
            print(problem, file=sys.stderr)
        return 1 if found else 0
    else:
        write_index(EXPERIMENTS)
    return 0


if __name__ == "__main__":
    sys.exit(main())
