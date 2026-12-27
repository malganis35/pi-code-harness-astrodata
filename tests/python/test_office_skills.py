"""The Word, PowerPoint and Excel skills: files are built, reopened and checked."""

import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Any

import pytest
from docx import Document
from openpyxl import load_workbook
from pptx import Presentation

SKILLS = Path(__file__).resolve().parents[2] / "skills"
SCRIPTS = {"word": "word.py", "powerpoint": "slides.py", "excel": "sheet.py"}


def load(skill: str) -> Any:
    path = SKILLS / skill / SCRIPTS[skill]
    spec = importlib.util.spec_from_file_location(f"office_{skill}", path)
    assert spec, path
    assert spec.loader, path
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def build(skill: str, content: object, out: Path, *extra: str) -> int:
    spec = out.with_suffix(".json")
    spec.write_text(json.dumps(content), encoding="utf-8")
    code: int = load(skill).main(["build", str(spec), str(out), *extra])
    return code


def read(skill: str, path: Path, capsys: pytest.CaptureFixture[str]) -> str:
    capsys.readouterr()
    assert load(skill).main(["read", str(path)]) == 0
    return capsys.readouterr().out


DOCUMENT = {
    "title": "Sales report",
    "blocks": [
        {"heading": "Summary", "level": 1},
        {"paragraph": "Revenue rose — é."},
        {"bullets": ["north", "south"]},
        {"numbered": ["first", "second"]},
        {"table": {"header": ["region", "amount"], "rows": [["north", 165], ["west", 200.5]]}},
    ],
}

DECK = {
    "title": "Sales",
    "subtitle": "Q3",
    "slides": [
        {"title": "Regions", "bullets": ["north", "south"], "notes": "say it"},
        {"title": "Figures", "table": {"header": ["region", "amount"], "rows": [["north", 1]]}},
    ],
}

BOOK = {
    "sheets": [
        {
            "name": "Orders",
            "header": ["region", "amount"],
            "rows": [["north", 120], ["south", 80.5], ["total", "=SUM(B2:B3)"]],
        },
        {
            "name": "Summary",
            "header": ["total", "note"],
            "rows": [["=Orders!B4", {"text": "=not a formula"}]],
        },
    ]
}


def test_a_word_document_has_the_structure_asked_for(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "report.docx"
    assert build("word", DOCUMENT, out) == 0

    document = Document(str(out))
    styles = [(p.style.name if p.style else "", p.text) for p in document.paragraphs]
    assert styles == [
        ("Title", "Sales report"),
        ("Heading 1", "Summary"),
        ("Normal", "Revenue rose — é."),
        ("List Bullet", "north"),
        ("List Bullet", "south"),
        ("List Number", "first"),
        ("List Number", "second"),
    ]
    cells = [[c.text for c in row.cells] for row in document.tables[0].rows]
    assert cells == [["region", "amount"], ["north", "165"], ["west", "200.5"]]

    text = read("word", out, capsys)
    for expected in ("# Summary", "Revenue rose", "| north | 165 |"):
        assert expected in text, text


def test_a_presentation_has_one_slide_per_entry(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "deck.pptx"
    assert build("powerpoint", DECK, out) == 0

    slides = list(Presentation(str(out)).slides)
    assert [s.shapes.title.text for s in slides if s.shapes.title] == [
        "Sales",
        "Regions",
        "Figures",
    ]
    assert slides[1].notes_slide.notes_text_frame is not None
    assert slides[1].notes_slide.notes_text_frame.text == "say it"
    table = next(s for s in slides[2].shapes if s.has_table)
    cells = [[c.text for c in row.cells] for row in table.table.rows]
    assert cells == [["region", "amount"], ["north", "1"]]

    text = read("powerpoint", out, capsys)
    for expected in ("Regions", "south", "say it", "| north | 1 |"):
        assert expected in text, text


def test_a_workbook_keeps_formulas_and_forced_text(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "book.xlsx"
    assert build("excel", BOOK, out) == 0

    book = load_workbook(out)
    assert book.sheetnames == ["Orders", "Summary"]
    orders, summary = book["Orders"], book["Summary"]
    assert [c.value for c in orders[1]] == ["region", "amount"]
    assert orders["A1"].font.bold
    assert orders.freeze_panes == "A2"
    assert orders["B3"].value == 80.5
    assert (orders["B4"].value, orders["B4"].data_type) == ("=SUM(B2:B3)", "f")
    assert summary["A2"].value == "=Orders!B4"
    assert (summary["B2"].value, summary["B2"].data_type) == ("=not a formula", "s")

    text = read("excel", out, capsys)
    for expected in ("## Orders", "=SUM(B2:B3)", "## Summary"):
        assert expected in text, text


@pytest.mark.parametrize(
    ("formula", "reason"),
    [
        ("=Missing!A1", "no sheet named Missing"),
        ("=SUM('No Where'!A1:A2)", "no sheet named No Where"),
        ('=WEBSERVICE("http://x")', "reaches outside"),
        ("=[other.xlsx]S!A1", "reaches outside"),
        ("=cmd|' /c calc'!A1", "reaches outside"),
        ("=SUM(A1:A2", "parentheses"),
        ('=HYPERLINK("http://x")', "reaches outside"),
    ],
)
def test_a_wrong_formula_writes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], formula: str, reason: str
) -> None:
    out = tmp_path / "book.xlsx"
    content = {"sheets": [{"name": "S", "header": ["a"], "rows": [[formula]]}]}
    assert build("excel", content, out) == 1
    assert reason in capsys.readouterr().err
    assert not out.exists()


def test_quoted_text_in_a_formula_is_data(tmp_path: Path) -> None:
    formula = '=A1&" | call( "&"Missing!A1"'
    content = {"sheets": [{"name": "S", "header": ["a"], "rows": [[formula]]}]}
    assert build("excel", content, tmp_path / "book.xlsx") == 0


@pytest.mark.parametrize(
    ("skill", "content"),
    [("word", DOCUMENT), ("powerpoint", DECK), ("excel", BOOK)],
)
def test_an_existing_file_is_not_replaced_without_force(
    tmp_path: Path, skill: str, content: object
) -> None:
    out = tmp_path / "mine.bin"
    out.write_bytes(b"mine")
    assert build(skill, content, out) == 1
    assert out.read_bytes() == b"mine"
    assert build(skill, content, out, "--force") == 0
    assert out.read_bytes() != b"mine"


@pytest.mark.parametrize(
    ("skill", "content"),
    [
        ("word", {"blocks": [{"chart": []}]}),
        ("word", {"block": []}),
        ("powerpoint", {"title": "t", "slides": [{"title": "s", "image": "x"}]}),
        ("excel", {"sheets": []}),
        ("excel", {"sheets": [{"name": "a/b", "header": [], "rows": []}]}),
    ],
)
def test_what_the_script_does_not_know_is_refused_not_dropped(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], skill: str, content: object
) -> None:
    out = tmp_path / "out.bin"
    assert build(skill, content, out) == 1
    assert capsys.readouterr().err.strip()
    assert not out.exists()


@pytest.mark.parametrize("skill", SCRIPTS)
def test_each_skill_is_named_after_its_folder_and_pins_its_library(skill: str) -> None:
    text = (SKILLS / skill / "SKILL.md").read_text(encoding="utf-8")
    assert text.startswith(f"---\nname: {skill}\ndescription: ")
    assert SCRIPTS[skill] in text
    script = (SKILLS / skill / SCRIPTS[skill]).read_text(encoding="utf-8")
    pinned = re.findall(r'^#   "([a-z-]+)==([0-9.]+)",$', script, re.MULTILINE)
    project = (SKILLS.parent / "pyproject.toml").read_text(encoding="utf-8")
    assert pinned, script[:200]
    for name, version in pinned:
        assert f'"{name}=={version}"' in project, name
