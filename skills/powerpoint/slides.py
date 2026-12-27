# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "python-pptx==1.0.2",
# ]
# ///
"""Build a PowerPoint deck from a JSON description, or print one as text.

uv run slides.py build spec.json out.pptx [--force]
uv run slides.py read file.pptx
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from pptx import Presentation

# Layouts of the default template.
TITLE, CONTENT, TITLE_ONLY = 0, 1, 5


def only(item: object, allowed: set[str], where: str) -> dict[str, Any]:
    """An object with known keys only: a misspelt key must not lose content silently."""
    if not isinstance(item, dict):
        raise ValueError(f"{where}: expected an object")
    unknown = sorted(set(item) - allowed)
    if unknown:
        raise ValueError(f"{where}: unknown key {', '.join(unknown)}")
    return item


def build(content: object) -> Any:
    spec = only(content, {"title", "subtitle", "slides"}, "deck")
    deck = Presentation()
    first = deck.slides.add_slide(deck.slide_layouts[TITLE])
    first.shapes.title.text = str(spec["title"])
    first.placeholders[1].text = str(spec.get("subtitle", ""))
    for number, raw in enumerate(spec["slides"], start=1):
        where = f"slide {number}"
        entry = only(raw, {"title", "bullets", "table", "notes"}, where)
        if "bullets" in entry and "table" in entry:
            raise ValueError(f"{where}: bullets or a table, not both")
        layout = TITLE_ONLY if "table" in entry else CONTENT
        slide = deck.slides.add_slide(deck.slide_layouts[layout])
        slide.shapes.title.text = str(entry["title"])
        if "table" in entry:
            add_table(deck, slide, entry["table"], where)
        else:
            body = slide.placeholders[1].text_frame
            body.text = "\n".join(str(line) for line in entry.get("bullets", []))
        if entry.get("notes"):
            slide.notes_slide.notes_text_frame.text = str(entry["notes"])
    return deck


def add_table(deck: Any, slide: Any, content: object, where: str) -> None:
    table = only(content, {"header", "rows"}, where)
    header, rows = table["header"], table["rows"]
    if not header or any(len(row) != len(header) for row in rows):
        raise ValueError(f"{where}: every row needs as many cells as the header")
    margin = deck.slide_width // 20
    top, width = deck.slide_height // 4, deck.slide_width - 2 * margin
    height = deck.slide_height // 16 * (1 + len(rows))
    shape = slide.shapes.add_table(1 + len(rows), len(header), margin, top, width, height)
    for y, row in enumerate([header, *rows]):
        for x, value in enumerate(row):
            shape.table.cell(y, x).text = str(value)


def text_of(path: Path) -> str:
    """One section per slide: its texts, its tables as rows of |, then its notes."""
    lines: list[str] = []
    for number, slide in enumerate(Presentation(str(path)).slides, start=1):
        lines.append(f"## Slide {number}")
        for shape in slide.shapes:
            if shape.has_table:
                for row in shape.table.rows:
                    lines.append("| " + " | ".join(c.text for c in row.cells) + " |")
            elif shape.has_text_frame and shape.text_frame.text:
                lines.append(shape.text_frame.text)
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame.text:
            lines.append(f"Notes: {slide.notes_slide.notes_text_frame.text}")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="slides.py")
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
        print(f"slides: missing key {error}", file=sys.stderr)
        return 1
    except Exception as error:
        print(f"slides: {error}", file=sys.stderr)
        return 1
    print(f"written: {args.out}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    sys.exit(main(sys.argv[1:]))
