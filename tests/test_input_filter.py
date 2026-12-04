"""The input sheet's filter buttons, the way to read the trades by date (#47).

The trade history sheet goes (owner, 2026-12-04): its rows are the input rows again,
sorted by date. The input sheet's heading row carries a filter over the trade columns
instead, and the date heading's button sorts the rows whole (seen in Google Sheets on
2026-12-04: the button survives the import, and a sort keeps every check). The button
takes room in each heading cell, so a heading that wraps is widened by it.
"""

from __future__ import annotations

import unicodedata

import pytest
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from owlfolio.sheet import labels, layout
from owlfolio.sheet.labels import Sheet
from owlfolio.sheet.layout import In
from shared_builds import Builds
from test_language import WORD_MARGIN

#: Characters the filter button takes beside a heading (about 20 pixels).
BUTTON = 3
#: The trade headings' widths before the button, at which each was seen whole in Google
#: Sheets (Korean, 2026-12-04; English since #36).
SEEN = {
    "ko": {"A": 13, "C": 10, "E": 15, "F": 16, "G": 9, "H": 10, "I": 17, "J": 11, "K": 11,
           "L": 18},
    "en": {"A": 13, "C": 10, "E": 20, "F": 16, "G": 12, "H": 13, "I": 23, "J": 11, "K": 13,
           "L": 18},
}  # fmt: skip


def shown(word: str) -> int:
    """A word's width in characters, a Hangul syllable counted twice."""
    return sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in word)


def lines_at(text: str, room: float) -> int:
    """How many lines `text` takes when wrapped `room` characters wide."""
    lines = 0
    for part in text.split("\n"):
        used: int | None = None
        for word in part.split():
            if used is None or used + 1 + shown(word) > room:
                used, lines = shown(word), lines + 1
            else:
                used += 1 + shown(word)
    return lines


def input_sheet(builds: Builds, lang: str) -> Worksheet:
    with labels.language(lang):
        return builds.read(lang)[labels.sheet_name(Sheet.INPUT)]


@pytest.mark.parametrize("lang", labels.LANGS)
def test_the_trade_headings_carry_a_filter(lang: str, builds: Builds) -> None:
    ws = input_sheet(builds, lang)
    area = layout.TRADE_COLS
    first = area.first_row - 1
    assert ws.auto_filter.ref == f"{area.first_col}{first}:{area.last_col}{area.last_row}"


@pytest.mark.parametrize("lang", labels.LANGS)
def test_each_heading_keeps_its_room_beside_the_button(lang: str, builds: Builds) -> None:
    """With the button in the cell, a heading takes no more lines than it was seen whole in,
    and a word that fitted on its own line still does (seen 2026-12-04: `받는 계좌 (이체,
    준비 중)` lost its last line at width 11)."""
    ws = input_sheet(builds, lang)
    hidden = set(In.HIDDEN)
    cut = []
    for c in ws[layout.TRADE_COLS.first_row - 1]:
        col = get_column_letter(c.column or 1)
        if col in hidden or col not in SEEN[lang]:
            continue
        text, width, seen = str(c.value), ws.column_dimensions[col].width, SEEN[lang][col]
        longest = max(map(shown, text.split()))
        more_lines = lines_at(text, width - WORD_MARGIN - BUTTON) > lines_at(
            text, seen - WORD_MARGIN
        )
        broken = longest + WORD_MARGIN <= seen and longest + WORD_MARGIN + BUTTON > width
        if more_lines or broken:
            cut.append((col, width, text))
    assert cut == []


@pytest.mark.parametrize("lang", labels.LANGS)
def test_the_input_sheet_teaches_the_sort(lang: str) -> None:
    """Sorting moves the rows whole; filtering hides whole rows, ② and ③ beside them too,
    so the words teach the sort only (#47)."""
    with labels.language(lang):
        sub = labels.INPUT["sub"]
    sort, heading = ("정렬", "날짜 제목") if lang == "ko" else ("sort", "Date heading")
    assert sort in sub.lower()
    assert heading in sub
