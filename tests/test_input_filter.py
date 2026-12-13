"""The input sheet's filter buttons, the way to read the trades by date (#47).

The trade history sheet goes (decided 2026-12-04): its rows are the input rows again,
sorted by date. The input sheet's heading row carries a filter over the trade columns
instead, and the date heading's button sorts the rows whole (seen in Google Sheets on
2026-12-04: the button survives the import, and a sort keeps every check). The button
takes room in each heading cell, so a heading that wraps is widened by it.
"""

from __future__ import annotations

import unicodedata

import pytest
from openpyxl.utils import column_index_from_string, get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from owlfolio.sheet import labels, layout
from owlfolio.sheet.digest import cells
from owlfolio.sheet.labels import Sheet
from owlfolio.sheet.layout import Check, In
from owlfolio.sheet.sheets import inputs, settings
from shared_builds import Builds
from test_language import CHAR_PX, PAD_PX, WIDTH_PX, WORD_MARGIN, room_of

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


#: Headings seen with a word broken beside the button, and the width they were seen at
#: (Google Sheets, 2026-12-04: `수수료·세금` showed as `수수료·세` / `금`).
SEEN_BROKEN = {"ko": {"J": 13}, "en": {}}


@pytest.mark.parametrize("lang", labels.LANGS)
def test_a_heading_seen_broken_is_wider_now(lang: str, builds: Builds) -> None:
    ws = input_sheet(builds, lang)
    narrow = {col: ws.column_dimensions[col].width for col in SEEN_BROKEN[lang]}
    assert {col: w for col, w in narrow.items() if w <= SEEN_BROKEN[lang][col]} == {}


#: The start of A2 that showed in a window about 1,090 pixels wide at 100% (Google Sheets:
#: Korean 2026-12-04, English 2026-12-05); the rest was past the right edge. Each is the
#: text A2 held then, and only its width is used.
SEEN_A2 = {
    "ko": "적는 곳은 이 시트 하나입니다. 구분을 고르면 적어야 할 빈칸은 밝게, 안 적는 칸은 "
    "어둡게 바뀝니다. 오른쪽으로 가면 ② 종목 설정, ③ 설정이 있습니다. 날짜순으로",
    "en": "This is the only sheet you type in. Pick a type, and the cells to fill turn bright "
    "and the ones to leave turn dark. The Da",
}
#: Characters to spare before the edge: counting characters is not measuring pixels, and
#: an English sentence counted 5 inside the edge did not show (#47).
A2_MARGIN = 10


@pytest.mark.parametrize("lang", labels.LANGS)
def test_the_input_sheet_teaches_the_sort_and_the_filter_where_they_show(lang: str) -> None:
    """With ② and ③ on their own sheet, a filter hides only trades, so A2 teaches both
    (#47). Their sentence ends inside what showed of A2 in a narrow window; the one after
    it names the settings sheet."""
    with labels.language(lang):
        sub, settings = labels.INPUT["sub"], labels.sheet_name(Sheet.SETTINGS)
    sort, kept = ("정렬", "거를") if lang == "ko" else ("Sort", "filter")
    sentence_end = sub.index(".", sub.index(kept)) + 1
    assert sort in sub[:sentence_end]
    assert shown(sub[:sentence_end]) + A2_MARGIN <= shown(SEEN_A2[lang])
    assert settings in sub[sentence_end:]


@pytest.mark.parametrize("lang", labels.LANGS)
def test_the_rows_a_filter_hides_hold_only_trades(lang: str, builds: Builds) -> None:
    """#47 (decided 2026-12-04, 3): from the first trade row down, nothing on the input sheet
    sits beside the trade columns and their checks but the import anchor, so a filter by
    value hides trades alone; ② and ③ are on the settings sheet."""
    ws = builds.read(lang, sample=True)[input_sheet(builds, lang).title]
    last_check = column_index_from_string(Check.MESSAGE)
    rows = ws.iter_rows(min_row=layout.TRADE_FIRST_ROW, min_col=last_check + 1)
    beside = [c.coordinate for row in rows for c in row if c.value is not None]
    assert beside == [f"{inputs.ANCHOR}{layout.TRADE_LAST_ROW}"]


@pytest.mark.parametrize("lang", labels.LANGS)
def test_only_the_trade_calculation_and_the_app_read_the_input_sheet(
    lang: str, builds: Builds
) -> None:
    """The input sheet holds only trades since ② and ③ left it (#119). Every other sheet
    reads the trades through the trade calculation, but for one cell named below, so no
    formula, conditional format or name outside the input sheet names it but that sheet's,
    `owl_trades` and the two
    names of the checks beside the trades (#153). The alert on
    codes whose currency is unknown read the codes found at their old place, the input
    sheet's K:L, which are To account and Note now. One cell of the lists sheet counts the
    checks asking for an amount (#360), so the warning's count is the red marks' count."""
    wb = builds.read(lang, sample=True)
    name = input_sheet(builds, lang).title
    with labels.language(lang):
        trades, lists = labels.sheet_name(Sheet.TRADES), labels.sheet_name(Sheet.LISTS)
    kinds = layout.WARNING_KINDS
    no_amount = f"{lists}!{kinds.first_col}{kinds.first_row + 1}"
    # A lists-sheet cell is named by its address, so no other cell there can name the input.
    texts = [(f"{ws.title}!{c.coordinate}" if ws.title == lists else ws.title,
              str(getattr(c.value, "text", c.value)))
             for ws in wb.worksheets if ws.title != name for c in cells(ws)
             if c.data_type == "f"]  # fmt: skip
    texts += [(ws.title, f) for ws in wb.worksheets if ws.title != name
              for cf in ws.conditional_formatting for rule in cf.rules
              for f in rule.formula]  # fmt: skip
    texts += [(n, str(d.attr_text)) for n, d in wb.defined_names.items()]
    assert len(texts) > 100
    allowed = {trades, no_amount, "owl_trades", "owl_trade_checks", "owl_trade_check_levels"}
    assert {at for at, text in texts if f"'{name}'!" in text} == allowed


@pytest.mark.parametrize("lang", labels.LANGS)
def test_the_settings_sheet_keeps_its_styled_rows_through_an_import(
    lang: str, builds: Builds
) -> None:
    """Like the input sheet (#62), its last styled row holds one value, so an import keeps
    the empty rows above it styled (review of #47's 7e)."""
    with labels.language(lang):
        name = labels.sheet_name(Sheet.SETTINGS)
    ws = builds.read(lang)[name]
    assert ws[f"{settings.ANCHOR}{layout.TICKER_LAST_ROW}"].value == "."


#: Width, in characters, by which ② ends inside a window about 1,090 pixels wide:
#: in Google Sheets (2026-12-05) 141 ended about 10 pixels past it in English.
WINDOW = 138
#: And ③'s values, pushed right by the price date (#154), inside one about 1,200 wide.
WIDE = 153


@pytest.mark.parametrize("lang", labels.LANGS)
def test_the_two_tables_to_type_show_first_on_the_settings_sheet(lang: str, builds: Builds) -> None:
    """② then ③, then the codes found, with ② inside the window and ③'s labels whole in
    their column (#47; the font is monospaced). Decided 2026-12-08: ③'s values may end past
    that window, inside a wider one, where they had to end inside it (#154). Whole means with
    the headings' margin: in Google Sheets `Target assets (KRW)`, 19 characters, lost its
    last two at width 20 (2026-12-05)."""
    with labels.language(lang):
        name = labels.sheet_name(Sheet.SETTINGS)
    ws = builds.read(lang)[name]
    end = column_index_from_string(layout.GOAL.col)
    assert end < column_index_from_string(layout.Found.CODE)
    seen = [ws.column_dimensions[get_column_letter(i)].width for i in range(1, end + 1)]
    assert sum(seen[: column_index_from_string(layout.Set.CHECK)]) <= WINDOW
    assert sum(seen) <= WIDE
    col = layout.SETTINGS_LABEL_COL
    room = ws.column_dimensions[col].width
    for cell in (layout.GOAL, layout.CONTRIBUTION):
        assert shown(str(ws[f"{col}{cell.row}"].value)) + WORD_MARGIN <= room
    # ③'s title, `③ 목표 자산과 넣을 금액 (원할 때만)` (#47 piece 12, decided 2026-12-05),
    # runs over the columns beside it up to the codes found, and ends before them.
    title = ws[f"{col}3"]
    scale = (title.font.sz or 10) / 10
    need = shown(str(title.value)) * CHAR_PX * scale + PAD_PX
    assert need <= room_of(ws, title) * WIDTH_PX
