# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "python-docx==1.2.0",
# ]
# ///
"""Build a Word document from a JSON description, or print one as text.

uv run word.py build spec.json out.docx [--force]
uv run word.py read file.docx
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from docx import Document
from docx.table import Table

LISTS = {"bullets": "List Bullet", "numbered": "List Number"}


def only(item: object, allowed: set[str], where: str) -> dict[str, Any]:
    """An object with known keys only: a misspelt key must not lose content silently."""
    if not isinstance(item, dict):
        raise ValueError(f"{where}: expected an object")
    unknown = sorted(set(item) - allowed)
    if unknown:
        raise ValueError(f"{where}: unknown key {', '.join(unknown)}")
    return item


def add_table(document: Any, content: object, where: str) -> None:
    table = only(content, {"header", "rows"}, where)
    header, rows = table["header"], table["rows"]
    if not header or any(len(row) != len(header) for row in rows):
        raise ValueError(f"{where}: every row needs as many cells as the header")
    grid = document.add_table(rows=1 + len(rows), cols=len(header), style="Light Grid Accent 1")
    for y, row in enumerate([header, *rows]):
        for x, value in enumerate(row):
            grid.cell(y, x).text = str(value)


def build(content: object) -> Any:
    spec = only(content, {"title", "blocks"}, "document")
    document = Document()
    if spec.get("title"):
        document.add_heading(str(spec["title"]), level=0)
    for number, raw in enumerate(spec["blocks"], start=1):
        where = f"block {number}"
        block = only(raw, {"heading", "level", "paragraph", "table", *LISTS}, where)
        kinds = sorted(set(block) - {"level"})
        if len(kinds) != 1:
            raise ValueError(f"{where}: give exactly one kind of content")
        kind, value = kinds[0], block[kinds[0]]
        if kind == "heading":
            document.add_heading(str(value), level=int(block.get("level", 1)))
        elif kind == "paragraph":
            document.add_paragraph(str(value))
        elif kind == "table":
            add_table(document, value, where)
        else:
            for line in value:
                document.add_paragraph(str(line), style=LISTS[kind])
    return document


def text_of(path: Path) -> str:
    """The body in order: headings as #, list items as -, tables as rows of |."""
    lines: list[str] = []
    for item in Document(str(path)).iter_inner_content():
        if isinstance(item, Table):
            lines += ["| " + " | ".join(c.text for c in row.cells) + " |" for row in item.rows]
            continue
        style = (item.style.name if item.style else None) or ""
        if style.startswith("Heading"):
            lines.append("#" * int(style.split()[-1]) + " " + item.text)
        elif style.startswith("List"):
            lines.append("- " + item.text)
        elif item.text:
            lines.append(item.text)
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="word.py")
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
        document = build(json.loads(args.spec.read_text(encoding="utf-8")))
        args.out.parent.mkdir(parents=True, exist_ok=True)
        document.save(str(args.out))
    except KeyError as error:
        print(f"word: missing key {error}", file=sys.stderr)
        return 1
    except Exception as error:
        print(f"word: {error}", file=sys.stderr)
        return 1
    print(f"written: {args.out}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    sys.exit(main(sys.argv[1:]))
