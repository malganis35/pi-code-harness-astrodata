---
name: word
description: Create or read Word documents (.docx) with headings, paragraphs, lists and tables. Use when the user asks for a Word file or gives one.
---

# Word documents

Use the script of this skill; do not write your own code for it. `<skill folder>` is the
absolute folder of this SKILL.md file, the one you have just read.

## Create

1. Write the description as JSON in a file, for example `report.json`:

```json
{"title": "Report", "blocks": [
  {"heading": "Summary", "level": 1},
  {"paragraph": "Text."},
  {"bullets": ["one", "two"]},
  {"numbered": ["first", "second"]},
  {"table": {"header": ["region", "amount"], "rows": [["north", 165]]}}
]}
```

2. Run `uv run <skill folder>/word.py build report.json <out file>`.
3. If it refuses, fix the JSON as the message says. Add `--force` only when the user asked to
   replace that file.
4. Run `uv run <skill folder>/word.py read <out file>` and check the content, then tell the user
   the path.

## Read or change an existing file

`uv run <skill folder>/word.py read <file>` prints it as text. To change a file, build a new
one under another name: looks and anything the description cannot express would be lost.

Each block holds one of `heading`, `paragraph`, `bullets`, `numbered` or `table`. Images, headers
and footers are not supported.
