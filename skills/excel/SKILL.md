---
name: excel
description: Create or read Excel workbooks (.xlsx) with several sheets and formulas. Use when the user asks for a spreadsheet or gives an .xlsx file.
---

# Excel workbooks

Use the script of this skill; do not write your own code for it. `<skill folder>` is the
absolute folder of this SKILL.md file, the one you have just read.

## Create

1. Write the description as JSON in a file, for example `report.json`:

```json
{"sheets": [
  {"name": "Orders", "header": ["region", "amount"],
   "rows": [["north", 120], ["south", 80.5], ["total", "=SUM(B2:B3)"]]}
]}
```

2. Run `uv run <skill folder>/sheet.py build report.json <out file>`.
3. If it refuses, fix the JSON as the message says. Add `--force` only when the user asked to
   replace that file.
4. Run `uv run <skill folder>/sheet.py read <out file>` and check the content, then tell the user
   the path.

## Read or change an existing file

`uv run <skill folder>/sheet.py read <file>` prints it as text. To change a file, build a new
one under another name: looks and anything the description cannot express would be lost.

A text starting with `=` is a formula. Put data that must stay text in `{"text": "=..."}`. Use
formulas for anything computed, so that the file stays right when the data changes. Formulas are
checked, not computed: `read` shows them as written. Formulas that call the network, another file
or a program are refused (`HYPERLINK` included). Charts are not supported.
