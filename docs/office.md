# Word, PowerPoint and Excel skills

Ask for a document, slides or a spreadsheet, or give one to read. Ours, in `skills/word/`, `skills/powerpoint/` and `skills/excel/`, written from the libraries' own interfaces.

```text
Make an Excel file report.xlsx from orders.csv, with a total computed by a formula.
```

The model writes a JSON description, and the skill's script builds the file. `uv` fetches the pinned library the first time (`python-docx` 1.2.0, `python-pptx` 1.0.2, `openpyxl` 3.1.5); nothing is installed in your project.

| Skill | Can write | Cannot |
| --- | --- | --- |
| `word` | title, headings, paragraphs, lists, tables | images, headers and footers |
| `powerpoint` | title slide, bullet or table slides, speaker notes | images, charts; text that overflows is not detected |
| `excel` | several sheets, formulas, bold frozen header | charts, cell formats |

- Each script can also print an existing file as text, so the model can read it. **That content is sent to your model provider.**
- An existing file is replaced only with `--force`. To change a file you made by hand, ask for a new name: its layout cannot be reproduced.
- A JSON key the script does not know is refused, so that content is not dropped silently.
- **Formulas are checked, not computed**: their parentheses and sheet names. Excel computes them when it opens the file. A formula that calls the network, another file or a program is refused, `HYPERLINK` included; this is a guard against hostile data, not a full filter.
- Default templates only: no company design.

Tried with the local model on macOS for one Excel file. Word and PowerPoint were not tried with a model; no file was opened in Office; nothing was tried by hand on Windows or Linux. Tests: `tests/python/test_office_skills.py`, `tests/integration/office.py`.
