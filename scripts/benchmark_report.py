#!/usr/bin/env python3
"""Compare the configurations of benchmark results: a Markdown report and a CSV file.

Provider errors are counted apart and left out of the rates. There is no global score.

Usage: uv run python scripts/benchmark_report.py RESULT.json... [--out report.md] [--csv out.csv]
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import statistics
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

# Results that differ in one of these do not belong in the same comparison.
SAME = ("model", "thinking", "context_window", "max_tokens", "timeout", "commit", "pi", "system")
MEASURES = (
    ("seconds", "Seconds"),
    ("tokens", "Tokens"),
    ("cost", "Cost (USD)"),
    ("turns", "Turns"),
    ("blocked", "Blocked"),
    ("verify_rounds", "Verify rounds"),
)
Run = dict[str, Any]


def wilson(passed: int, total: int) -> tuple[float, float]:
    """95 % interval of a success rate; holds for small samples and rates near 0 or 1."""
    if not total:
        return 0.0, 1.0
    z = 1.96
    rate = passed / total
    scale = 1 + z * z / total
    middle = (rate + z * z / (2 * total)) / scale
    half = z * math.sqrt(rate * (1 - rate) / total + z * z / (4 * total * total)) / scale
    return max(0.0, middle - half), min(1.0, middle + half)


def load(paths: list[Path]) -> tuple[list[Run], dict[str, Any]]:
    runs: list[Run] = []
    context: dict[str, Any] = {}
    for path in paths:
        report = json.loads(path.read_text(encoding="utf-8"))
        for key in SAME:
            value = report.get(key)
            if context.setdefault(key, value) != value:
                raise ValueError(f"{path.name}: {key} differs ({value!r}, {context[key]!r})")
        for task in report["tasks"]:
            used = (task.get("input_tokens"), task.get("output_tokens"))
            total = None if None in used else sum(used)
            runs.append({**task, "tokens": total, "date": report.get("date")})
    return runs, context


def spread(runs: list[Run], key: str) -> str:
    """Median and range of the runs that report a value."""
    values = [r[key] for r in runs if r.get(key) is not None]
    if not values:
        return ""
    short: Callable[[float], str] = lambda v: f"{v:.4g}"  # noqa: E731
    return f"{short(statistics.median(values))} ({short(min(values))}-{short(max(values))})"


def summarize(runs: list[Run]) -> dict[str, Any]:
    counted = [r for r in runs if r["status"] != "infra"]
    passed = sum(r["status"] == "pass" for r in counted)
    low, high = wilson(passed, len(counted))
    return {
        "passed": passed,
        "runs": len(counted),
        "low": low,
        "high": high,
        "infra": len(runs) - len(counted),
        **{key: spread(counted, key) for key, _ in MEASURES},
    }


def rows(runs: list[Run]) -> list[dict[str, Any]]:
    """One row per task and configuration, then per kind, then overall."""
    configs = sorted({r["config"] for r in runs})
    groups: list[tuple[str, str, list[Run]]] = []
    for task in sorted({r["task"] for r in runs}):
        groups.append(("task", task, [r for r in runs if r["task"] == task]))
    for kind in sorted({r["kind"] for r in runs if r["kind"]}):
        groups.append(("kind", kind, [r for r in runs if r["kind"] == kind]))
    groups.append(("all", "all tasks", runs))
    return [
        {"level": level, "name": name, "config": config, **summarize(chosen)}
        for level, name, members in groups
        for config in configs
        if (chosen := [r for r in members if r["config"] == config])
    ]


def verdict(bare: dict[str, Any], harness: dict[str, Any], name: str = "with the harness") -> str:
    if (
        not bare["runs"]
        or not harness["runs"]
        or (bare["low"] <= harness["high"] and harness["low"] <= bare["high"])
    ):
        return "not shown"
    return f"higher {name}" if harness["low"] > bare["high"] else f"lower {name}"


def differences(table: list[dict[str, Any]]) -> list[str]:
    """`harness` against `bare`; without `bare`, each variant against the one without verify."""
    pairs = {(r["level"], r["name"], r["config"]): r for r in table}
    baseline = "bare" if any(r["config"] == "bare" for r in table) else "harness-no-verify"
    found = []
    for (level, name, config), row in pairs.items():
        base = pairs.get((level, name, baseline))
        if base is None or config == baseline or (baseline == "bare" and config != "harness"):
            continue
        if baseline == "bare":
            found.append(f"| {name} | {verdict(base, row)} |")
        else:
            found.append(f"| {name} | {config}: {verdict(base, row, f'than {baseline}')} |")
    return found


def markdown(runs: list[Run], context: dict[str, Any]) -> str:
    table = rows(runs)
    dates = sorted({str(r["date"]) for r in runs})
    lines = ["# Benchmark comparison", "", f"Runs: {len(runs)}. Dates: {', '.join(dates)}.", ""]
    lines += [f"- {key}: {context[key]}" for key in SAME]
    lines += ["", "## Success", ""]
    lines += ["| Level | Name | Configuration | Passed | 95 % interval | Provider errors |"]
    lines += ["| --- | --- | --- | --- | --- | --- |"]
    for row in table:
        interval = f"{row['low']:.0%} to {row['high']:.0%}" if row["runs"] else ""
        lines.append(
            f"| {row['level']} | {row['name']} | {row['config']} | {row['passed']}/{row['runs']}"
            f" | {interval} | {row['infra']} |"
        )
    compared = differences(table)
    if compared:
        lines += ["", "## Is there a difference in success?", ""]
        lines += ["| Name | Difference |", "| --- | --- |", *compared]
        lines += ["", '"Not shown" means the intervals overlap, not that both are equal.']
    lines += ["", "## Median and range", ""]
    titles = " | ".join(title for _, title in MEASURES)
    lines += [f"| Name | Configuration | {titles} |"]
    lines += ["| --- " * (2 + len(MEASURES)) + "|"]
    for row in table:
        values = " | ".join(row[key] for key, _ in MEASURES)
        lines.append(f"| {row['name']} | {row['config']} | {values} |")
    lines += ["", "These runs are unattended: the result says nothing about interactive work.", ""]
    return "\n".join(lines)


def to_csv(runs: list[Run]) -> str:
    table = rows(runs)
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(table[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(table)
    return out.getvalue()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("results", nargs="+", type=Path)
    parser.add_argument("--out", type=Path, help="write the Markdown report here")
    parser.add_argument("--csv", type=Path, help="write the table as CSV here")
    args = parser.parse_args(argv)
    try:
        runs, context = load(args.results)
    except ValueError as error:
        parser.error(str(error))
    if not runs:
        parser.error("no run in these files")
    report = markdown(runs, context)
    if args.out:
        args.out.write_text(report, encoding="utf-8")
    else:
        print(report)
    if args.csv:
        args.csv.write_text(to_csv(runs), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
