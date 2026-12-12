"""A blocked automatic column of the input sheet is named, and the note over them says not to
type or paste into them (#398).

Each automatic column (M to S) is one array formula in its heading cell. A value in a cell of
its result area keeps it from spreading: the heading shows an error and the column is empty.
A cell above the headings, in no result area, then names the blocked columns; with none
blocked it is empty.

Seams: the built workbook saved and read back (the cells, their formula text, the widths).
That the heading cell of a blocked column reads as an error, and that the message appears, is
seen in Google Sheets only: the issue records a check of the first (2026-12-13).
"""

from __future__ import annotations

import re

import pytest
from openpyxl.utils import column_index_from_string

from owlfolio.sheet import layout
from owlfolio.sheet.labels import Sheet, language, sheet_name
from shared_builds import Builds

LANGS = ("ko", "en")
HEADING_ROW = layout.TRADE_FIRST_ROW - 1  # the formula sits in the heading cell


def _width(text: str) -> int:
    """How many digit-widths a text takes: a wide (Hangul) character takes two."""
    return sum(2 if ord(ch) > 0x2E80 else 1 for ch in text)


def _automatic_columns(ws) -> list[str]:  # type: ignore[no-untyped-def]
    """The columns whose heading cell holds one array formula, read from the sheet itself."""
    return [
        cell.column_letter for cell in ws[HEADING_ROW] if str(cell.value).startswith("=VSTACK(")
    ]


@pytest.mark.parametrize("lang", LANGS)
def test_the_message_names_every_automatic_column_by_its_heading_cell(
    builds: Builds, lang: str
) -> None:
    wb = builds.read(lang)
    with language(lang):
        ws = wb[sheet_name(Sheet.INPUT)]
        formula = str(ws[layout.BLOCKED_NOTICE.a1].value)
    columns = _automatic_columns(ws)
    assert columns == ["M", "N", "O", "P", "Q", "R", "S"]
    tested = re.findall(rf"ISERROR\(\${{1}}([A-Z]+)\${HEADING_ROW}\)", formula)
    assert tested == columns  # every one, and no other cell
    assert formula.startswith("=")
    assert ',"")' in formula  # a column that is not blocked adds nothing to the list
    assert re.search(r'IF\(\w+="","",', formula)  # none blocked: the cell is empty


@pytest.mark.parametrize("lang", LANGS)
def test_the_message_sits_in_no_result_area_and_cuts_off_no_other_text(
    builds: Builds, lang: str
) -> None:
    wb = builds.read(lang)
    with language(lang):
        ws = wb[sheet_name(Sheet.INPUT)]
        cell = layout.BLOCKED_NOTICE
    assert cell.row < HEADING_ROW  # a result area runs from its heading cell down
    assert cell.col in _automatic_columns(ws)  # over the automatic columns
    # The sheet's line of text on row 2 runs on to the right over empty cells: a cell on row 2
    # would cut it off.
    assert [c.coordinate for c in ws[2][1:] if c.value not in (None, "")] == []
    # The message runs on to the right over empty cells, so none of them holds anything.
    right = [
        c.coordinate
        for c in ws[cell.row][column_index_from_string(cell.col) :]
        if c.value not in (None, "")
    ]
    assert right == []


@pytest.mark.parametrize("lang", LANGS)
def test_the_note_over_the_automatic_columns_says_not_to_type_or_paste(
    builds: Builds, lang: str
) -> None:
    wb = builds.read(lang)
    with language(lang):
        ws = wb[sheet_name(Sheet.INPUT)]
        text = str(ws[f"{layout.Check.MESSAGE}3"].value)
        width = ws.column_dimensions[layout.Check.MESSAGE].width
    word = {"ko": "붙여넣기", "en": "paste"}[lang]
    assert word in text
    # Its neighbour holds the message, so the note is cut off where its column ends.
    assert _width(text) <= width
