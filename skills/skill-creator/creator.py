# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Create a skill in the quarantine, check its form, and try it once the gate approved it.

uv run creator.py new <name> "<description>"
uv run creator.py check <skill folder>
uv run creator.py try <name> cases.json

A trial runs each case twice with `pi -p`, with the skill and without any skill, each in a
new folder (empty, or a copy of the case's "from" folder), and writes a static HTML report.
It costs two model runs per case.
"""

import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

NAME = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
# Pi's limits (docs/skills.md), then where a skill starts to cost more than it should.
MAX_NAME, MAX_DESCRIPTION = 64, 1024
LONG_DESCRIPTION, LONG_BODY = 320, 500
FILE = re.compile(r"(?:<skill folder>/|`(?=(?:scripts|references|assets)/))([\w./-]+\w)")
RUN_TIMEOUT = 600
# Never copied into a trial: the run reads its folder and sends what it reads to the model.
SECRET = re.compile(r"(\.env(\..*)?|.*\.(pem|key|p12|pfx)|(mcp-)?auth\.json|id_[a-z0-9]+)", re.I)

TEMPLATE = """---
name: {name}
description: {description}
---

# {name}

TODO: the steps to follow, in order. Say what to run, what to check and when to stop.

## Do not

TODO: what this skill must not be used for, or must not do.
"""


def agents() -> Path:
    return Path.home() / ".agents"


def new(name: str, description: str) -> int:
    if not NAME.fullmatch(name) or len(name) > MAX_NAME:
        raise ValueError("a name has lowercase letters, numbers and single hyphens, 64 at most")
    folder = agents() / "skills-quarantine" / name
    if folder.exists() or (agents() / "skills" / name).exists():
        raise ValueError(f"a skill named {name} already exists")
    folder.mkdir(parents=True)
    text = TEMPLATE.format(name=name, description=json.dumps(description, ensure_ascii=False))
    (folder / "SKILL.md").write_text(text, encoding="utf-8", newline="\n")
    print(f"written: {folder / 'SKILL.md'}")
    return 0


def frontmatter(text: str, errors: list[str]) -> tuple[dict[str, str], str]:
    """The one-line `key: value` pairs, refusing what Pi's YAML reader would not take."""
    match = re.match(r"---\r?\n(.*?)\r?\n---\r?\n?(.*)", text, re.DOTALL)
    if not match:
        errors.append("SKILL.md must start with a header between two --- lines")
        return {}, text
    values: dict[str, str] = {}
    for line in match[1].splitlines():
        key, colon, value = line.partition(":")
        value = value.strip()
        if not colon or key != key.strip():
            continue
        if value[:1] in (">", "|"):
            errors.append(f"write {key} on one line")
        elif value[:1] == '"':
            try:
                value = str(json.loads(value))
            except ValueError:
                errors.append(f"{key}: the quotes are not closed")
        elif value[:1] != "'" and (": " in value or " #" in value):
            errors.append(f'quote {key}: it holds ": " or " #"')
        values[key] = value.strip("'")
    return values, match[2]


def inspect(folder: Path) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    page = folder / "SKILL.md"
    if not page.is_file():
        return [f"no SKILL.md in {folder}"], warnings
    if any(p.is_symlink() for p in [folder, *folder.rglob("*")]):
        errors.append("a link is in the folder: the gate refuses it")
    text = page.read_text(encoding="utf-8")
    values, body = frontmatter(text, errors)
    name, description = values.get("name", ""), values.get("description", "")
    if name != folder.resolve().name or not NAME.fullmatch(name) or len(name) > MAX_NAME:
        errors.append(f"name must be the folder's, {folder.resolve().name}, in lowercase-hyphens")
    if not description:
        errors.append("no description: Pi would not load the skill")
    elif len(description) > MAX_DESCRIPTION:
        errors.append(f"the description is over {MAX_DESCRIPTION} characters")
    elif len(description) > LONG_DESCRIPTION:
        warnings.append(f"long description: it is sent with every request ({len(description)})")
    if description and not re.search(r"\b(when(ever)?|use (this |it )?for)\b", description, re.I):
        warnings.append("say when to use it: 'Use when ...'")
    if "TODO" in body:
        errors.append("a TODO is left in SKILL.md")
    for found in sorted(set(FILE.findall(body))):
        if not (folder / found).is_file():
            errors.append(f"SKILL.md names {found}, which is not in the folder")
    if len(body.splitlines()) > LONG_BODY:
        warnings.append(f"long instructions: move details to references/ (over {LONG_BODY} lines)")
    return errors, warnings


def check(folder: Path) -> int:
    errors, warnings = inspect(folder)
    for line in errors:
        print(f"error: {line}")
    for line in warnings:
        print(f"warning: {line}")
    size = sum(p.stat().st_size for p in folder.rglob("*") if p.is_file())
    print(f"{len(errors)} errors, {len(warnings)} warnings, {size} bytes")
    return 1 if errors else 0


def approved(name: str) -> bool:
    """Whether skill-gate passed it. A skill changed since then is refused by the gate itself."""
    try:
        register = json.loads((agents() / "skill-gate.json").read_text(encoding="utf-8"))
        entry = register[str(agents() / "skills" / name)]
        return bool(entry.get("hash")) and not entry.get("blocked")
    except (OSError, ValueError, KeyError, AttributeError):
        return False


def pi_command() -> list[str]:
    """`pi`, or what SKILL_CREATOR_PI names: a .js or .py file runs with its interpreter."""
    named = os.environ.get("SKILL_CREATOR_PI")
    if named and named.endswith(".py"):
        return [sys.executable, named]
    if named and named.endswith((".js", ".cjs")):
        return ["node", named]
    found = named or shutil.which("pi")
    if not found:
        raise ValueError("pi is not on PATH: set SKILL_CREATOR_PI")
    return [found]


def read_cases(path: Path) -> list[dict[str, Any]]:
    cases = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(cases, list) or not cases:
        raise ValueError("the cases file holds a list of cases")
    for case in cases:
        if not case.get("prompt") or not (case.get("expect") or case.get("files")):
            raise ValueError("a case needs a prompt, and expect (texts) or files (names)")
        if "from" in case:
            check_source(Path(str(case["from"])))
    return cases


def check_source(source: Path) -> None:
    """A folder of this project, without links or secrets, to start a run from."""
    if not source.is_dir() or Path.cwd().resolve() not in source.resolve().parents:
        raise ValueError(f"from: {source} is not a folder inside the project")
    for path in [source, *source.rglob("*")]:
        if path.is_symlink():
            raise ValueError(f"from: {path} is a link")
        if path.is_file() and SECRET.fullmatch(path.name) and path.suffix != ".pub":
            raise ValueError(f"from: {path} looks like a secret, it is not copied")


def content(path: Path) -> bytes | None:
    return path.read_bytes() if path.is_file() else None


def run(case: dict[str, Any], skill: str | None) -> dict[str, Any]:
    """One `pi -p` in a new folder. The prompt goes through stdin, never a command line."""
    prompt = f"/skill:{skill} {case['prompt']}" if skill else str(case["prompt"])
    command = [*pi_command(), "-p", "--no-session", *([] if skill else ["--no-skills"])]
    started = time.monotonic()
    wanted = [str(f) for f in case.get("files", [])]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        if "from" in case:
            shutil.copytree(str(case["from"]), tmp, dirs_exist_ok=True)
        before = {f: content(Path(tmp) / f) for f in wanted}
        try:
            done = subprocess.run(  # noqa: S603 (pi, the prompt on stdin)
                command,
                cwd=tmp,
                input=prompt,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=RUN_TIMEOUT,
                check=False,
            )
            output, code = done.stdout or done.stderr, done.returncode
        except subprocess.TimeoutExpired:
            output, code = f"no end after {RUN_TIMEOUT} s", 1
        missing = [t for t in case.get("expect", []) if str(t).lower() not in output.lower()]
        # A file that was there from the start counts only when the run changed it.
        for f in wanted:
            after = content(Path(tmp) / f)
            if after is None or after == before[f]:
                missing.append(f)
    return {
        "passed": code == 0 and not missing,
        "missing": missing,
        "output": output[-4000:],
        "seconds": round(time.monotonic() - started),
    }


def report(name: str, rows: list[tuple[dict[str, Any], dict[str, Any], dict[str, Any]]]) -> str:
    def cell(result: dict[str, Any]) -> str:
        verdict = "passed" if result["passed"] else "failed"
        missing = ", ".join(str(m) for m in result["missing"])
        return (
            f"<td><b>{verdict}</b>, {result['seconds']} s<br>"
            f"{html.escape('missing: ' + missing) if missing else ''}"
            f"<pre>{html.escape(result['output'])}</pre></td>"
        )

    lines = "".join(
        f"<tr><th>{html.escape(str(case['prompt']))}</th>{cell(with_)}{cell(without)}</tr>"
        for case, with_, without in rows
    )
    return (
        '<!doctype html><meta charset="utf-8">'
        f"<title>{name}</title><style>body{{font-family:sans-serif}}"
        "table{border-collapse:collapse;width:100%}td,th{border:1px solid #888;padding:.5em;"
        "vertical-align:top;text-align:left}pre{white-space:pre-wrap}</style>"
        f"<h1>Trial of {name}</h1><table><tr><th>Case</th><th>With the skill</th>"
        f"<th>Without any skill</th></tr>{lines}</table>"
    )


def trial(name: str, cases_file: Path) -> int:
    if not NAME.fullmatch(name) or not approved(name):
        raise ValueError(f"{name} is not approved: run /skill-gate {name} in Pi first")
    cases = read_cases(cases_file)
    rows = [(case, run(case, name), run(case, None)) for case in cases]
    out = Path("artifacts") / f"skill-{name}-report.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(report(name, rows), encoding="utf-8")
    scores = [sum(row[i]["passed"] for row in rows) for i in (1, 2)]
    total = len(rows)
    print(f"with the skill {scores[0]}/{total}, without it {scores[1]}/{total}")
    print(f"report: {out}")
    return 0 if scores[0] == total else 1


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="creator.py")
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("new")
    make.add_argument("name")
    make.add_argument("description")
    commands.add_parser("check").add_argument("folder", type=Path)
    run_cases = commands.add_parser("try")
    run_cases.add_argument("name")
    run_cases.add_argument("cases", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "new":
            return new(args.name, args.description)
        if args.command == "check":
            return check(args.folder)
        return trial(args.name, args.cases)
    except Exception as error:
        print(f"skill-creator: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    sys.exit(main(sys.argv[1:]))
