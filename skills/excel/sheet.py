# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "openpyxl==3.1.5",
# ]
# ///
"""Build an Excel workbook from a JSON description, or print one as text.

uv run sheet.py build spec.json out.xlsx [--force]
uv run sheet.py read file.xlsx

A text starting with = is a formula; {"text": "=..."} keeps it as text. Formulas are checked
for their form and their sheet names, not computed: Excel computes them when it opens the file.
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

# A formula that calls the network, another file or a program. CSV data can carry one.
CALLS = r"\b(WEBSERVICE|HYPERLINK|IMPORTDATA|RTD|CALL|REGISTER)\s*\("
OUTSIDE = re.compile(CALLS + r"|\[[^\]]*\.xl|\|", re.I)
QUOTED = re.compile(r'"[^"]*"')
SHEET = re.compile(r"'((?:[^']|'')+)'!|([A-Za-z_][A-Za-z0-9_.]*)!")


def only(item: object, allowed: set[str], where: str) -> dict[str, Any]:
    """An object with known keys only: a misspelt key must not lose content silently."""
    if not isinstance(item, dict):
        raise ValueError(f"{where}: expected an object")
    unknown = sorted(set(item) - allowed)
    if unknown:
        raise ValueError(f"{where}: unknown key {', '.join(unknown)}")
    return item


def check_formula(formula: str, names: list[str], where: str) -> None:
    # Text between double quotes is data: a | or a name in it calls nothing.
    bare = QUOTED.sub('""', formula)
    if OUTSIDE.search(bare):
        raise ValueError(f"{where}: {formula} reaches outside the workbook")
    if bare.count("(") != bare.count(")"):
        raise ValueError(f"{where}: {formula} has unbalanced parentheses")
    known = {name.lower() for name in names}
    for quoted, plain in SHEET.findall(bare):
        name = quoted.replace("''", "'") or plain
        if name.lower() not in known:
            raise ValueError(f"{where}: {formula}: there is no sheet named {name}")


def fill(cell: Any, value: object, names: list[str], where: str) -> None:
    if isinstance(value, dict):
        cell.value = str(only(value, {"text"}, where)["text"])
        cell.data_type = "s"
        return
    if isinstance(value, str) and value.startswith("="):
        check_formula(value, names, where)
    elif value is not None and not isinstance(value, str | int | float | bool):
        raise ValueError(f"{where}: a cell is a text, a number, true, false or null")
    cell.value = value


def build(content: object) -> Any:
    spec = only(content, {"sheets"}, "workbook")
    sheets = [only(s, {"name", "header", "rows"}, "sheet") for s in spec["sheets"]]
    if not sheets:
        raise ValueError("a workbook needs at least one sheet")
    names = [str(s["name"]) for s in sheets]
    if len({n.lower() for n in names}) != len(names) or any(len(n) > 31 for n in names):
        raise ValueError("sheet names must differ and have 31 characters at most")
    book = Workbook()
    for empty in list(book.worksheets):
        book.remove(empty)
    for name, entry in zip(names, sheets, strict=True):
        sheet = book.create_sheet(name)
        table = [entry["header"], *entry["rows"]]
        for y, row in enumerate(table, start=1):
            for x, value in enumerate(row, start=1):
                fill(sheet.cell(y, x), value, names, f"{name}!{get_column_letter(x)}{y}")
        for cell in sheet[1]:
            cell.font = Font(bold=True)
        sheet.freeze_panes = "A2"
        for x in range(1, sheet.max_column + 1):
            letter = get_column_letter(x)
            longest = max(len(str(c.value or "")) for c in sheet[letter])
            sheet.column_dimensions[letter].width = min(max(longest + 2, 10), 60)
    return book


def text_of(path: Path) -> str:
    """One section per sheet, one line per row, formulas as written."""
    lines: list[str] = []
    for sheet in load_workbook(path, read_only=True).worksheets:
        lines.append(f"## {sheet.title}")
        for row in sheet.iter_rows(values_only=True):
            lines.append("| " + " | ".join("" if v is None else str(v) for v in row) + " |")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="sheet.py")
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("build")
    make.add_argument("spec", type=Path)
    make.add_argument("out", type=Path)
    make.add_argument("--force", action="store_true", help="replace an existing file")
    commands.add_parser("read").add_argument("file", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "read":
            print(text_of(args.file))
            return 0
        if args.out.exists() and not args.force:
            raise ValueError(f"{args.out} exists: use --force to replace it")
        book = build(json.loads(args.spec.read_text(encoding="utf-8")))
        args.out.parent.mkdir(parents=True, exist_ok=True)
        book.save(str(args.out))
    except KeyError as error:
        print(f"sheet: missing key {error}", file=sys.stderr)
        return 1
    except Exception as error:
        print(f"sheet: {error}", file=sys.stderr)
        return 1
    print(f"written: {args.out}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    sys.exit(main(sys.argv[1:]))
