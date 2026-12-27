---
name: powerpoint
description: Create or read PowerPoint decks (.pptx) with bullet slides, table slides and speaker notes. Use when the user asks for slides or gives a .pptx file.
---

# PowerPoint decks

Use the script of this skill; do not write your own code for it. `<skill folder>` is the
absolute folder of this SKILL.md file, the one you have just read.

## Create

1. Write the description as JSON in a file, for example `report.json`:

```json
{"title": "Sales", "subtitle": "Third quarter", "slides": [
  {"title": "Regions", "bullets": ["north", "south"], "notes": "What to say."},
  {"title": "Figures", "table": {"header": ["region", "amount"], "rows": [["north", 165]]}}
]}
```

2. Run `uv run <skill folder>/slides.py build report.json <out file>`.
3. If it refuses, fix the JSON as the message says. Add `--force` only when the user asked to
   replace that file.
4. Run `uv run <skill folder>/slides.py read <out file>` and check the content, then tell the user
   the path.

## Read or change an existing file

`uv run <skill folder>/slides.py read <file>` prints it as text. To change a file, build a new
one under another name: looks and anything the description cannot express would be lost.

A title slide is added from `title` and `subtitle`. A slide holds `bullets` or a `table`, not both.
Keep six short bullets and eight table rows at most: text that overflows is not detected.
Images and charts are not supported.
