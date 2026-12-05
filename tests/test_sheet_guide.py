"""The guide sheet ("사용법"): the old builder's guide without its Apps Script sections.

Decided for #5: the three sections that depend on the old Apps Script (turning
on automatic recording, opening the phone app, the code to paste) are not
ported, because copying an Apps Script into the sheet leaves the product; the
app creates the sheet and reads and writes it itself. Everything above them is
ported unchanged. `data/old_guide_prefix.json` holds the old guide's digest of
the rows above the first of those sections, made once from the prototype's
blank and sample output and replaced when #33 reworded two sentences, when #34
moved per-ticker settings to their own table, when #40 added the trade
history's line, which moved the first left-out row down by one, when #35
took the US defaults, when #47 added a row on money beyond what is held, and
when #47 took the trade history's line out and added a row on sorting the
input sheet by date, which kept the cut, when #47 added the settings
sheet's line, and when #47 fitted the guide to a narrow window and added four
lines, which moved the cut down by four (docs/builder/port.md lists such
changes).
"""

from __future__ import annotations

import json
import unicodedata
from pathlib import Path

import pytest
from openpyxl.utils import column_index_from_string, get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from old_build import KINDS
from owlfolio.sheet import labels, layout, style
from owlfolio.sheet.digest import digest
from owlfolio.sheet.labels import Sheet
from owlfolio.sheet.sheets import guide
from shared_builds import Builds
from test_input_filter import WINDOW
from test_language import CHAR_PX, HANGUL_PX, LINE_HEIGHT, PAD_PX, WIDTH_PX, room_of, width_of

PREFIX = json.loads(Path(__file__).with_name("data").joinpath("old_guide_prefix.json").read_text())
CUT = int(PREFIX["before_row"])


def built(kind: str, builds: Builds) -> Worksheet:
    return builds.sheet(Sheet.GUIDE, guide.build, sample=kind == "sample")


@pytest.mark.parametrize("kind", KINDS)
def test_the_guide_above_the_apps_script_sections_equals_the_old_build(
    kind: str, builds: Builds
) -> None:
    ws = built(kind, builds)
    assert digest(ws, CUT) == PREFIX[kind]


def test_the_last_line_is_where_layout_says(builds: Builds) -> None:
    """The finalize step trims below layout.GD_LAST_ROW."""
    ws = built("blank", builds)
    rows = [c.row for row in ws.iter_rows() for c in row if c.value is not None]
    assert max(rows) == layout.GD_LAST_ROW


def test_per_ticker_settings_are_taught_in_the_settings_table(builds: Builds) -> None:
    """#34: name and asset class are no longer typed on trade rows; settings go in ②, on
    the settings sheet since #47."""
    ws = built("blank", builds)
    text = [str(c.value) for row in ws.iter_rows() for c in row if c.value is not None]
    assert not any("종목명" in t and "처음 한 번" in t for t in text)
    assert "종목명·자산군" not in text  # the per-type table's column
    assert not any(t.startswith("그 종목의 거래 줄") for t in text)
    for topic in ("종목의 현재가가 0 이다", "종목명이 영어로 나온다", "자산군이 틀리게 나온다"):
        answer = text[text.index(topic) + 1]
        assert "설정 시트 ② 종목 설정" in answer, topic


def test_the_guide_teaches_the_us_defaults(builds: Builds) -> None:
    """#35: codes are written the US way, and a rise is green."""
    ws = built("blank", builds)
    text = [str(c.value) for row in ws.iter_rows() for c in row if c.value is not None]
    assert "005930" not in text  # no example types a bare six-digit code
    assert text.count("KRX:005930") == 2
    assert not any("여섯 자리 숫자는 알아서" in t or "국내는 여섯 자리" in t for t in text)
    assert any("KRX:005930" in t and "KOSDAQ:" in t and "AAPL" in t for t in text)
    colors = "오르면 초록, 내리면 빨강입니다. 파란 글씨 칸은 입력 시트와 설정 시트에만 있습니다."
    assert colors in text
    no_price = text[text.index("종목의 현재가가 0 이다") + 1]
    assert "거래소" in no_price
    assert "KOSDAQ:" in no_price


def test_the_trades_by_date_are_the_input_sheets_sort(builds: Builds) -> None:
    """#47: the trade history (#40) is gone; reading the trades by date is a row of the
    stuck table, right after adding an old trade, and no sheet line names it. With ② and
    ③ on their own sheet, the row says a filter hides only trades."""
    ws = built("blank", builds)
    rows = {ws[f"B{r}"].value: r for r in range(1, ws.max_row + 1)}
    assert "거래 내역" not in rows
    row = rows["거래를 날짜순으로 보고 싶다"]
    assert row == rows["예전 거래를 중간에 넣었다"] + 1
    assert ws[f"C{row}"].value == (
        "입력 시트 날짜 제목의 단추에서 정렬을 고릅니다. 줄이 통째로 움직입니다. 값으로 "
        "걸러도 거래 줄만 숨습니다."
    )


def wide(text: str) -> int:
    """A text's width in characters, a Hangul syllable counted twice."""
    return sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in text)


def pixels(text: str, scale: float = 1.0) -> float:
    """A text's width in pixels as measured in Google Sheets, at `scale` of 10 points."""
    return scale * sum(HANGUL_PX if unicodedata.east_asian_width(ch) in "WF" else CHAR_PX
                       for ch in text)  # fmt: skip


def wrapped_lines(text: str, room: float, scale: float) -> int:
    """Lines `text` takes wrapped at `room` pixels, word by word."""
    lines, used, space = 1, 0.0, pixels(" ", scale)
    for word in text.split():
        w = pixels(word, scale)
        if used and used + space + w > room:
            lines, used = lines + 1, w
        else:
            used = used + space + w if used else w
    return lines


@pytest.mark.parametrize("lang", labels.LANGS)
def test_every_line_of_the_guide_shows_inside_a_narrow_window(lang: str, builds: Builds) -> None:
    """#47 piece 12 (owner, 2026-12-05): in a window about 1,090 pixels wide the stuck
    table's long answers were cut at the right edge. The guide now ends inside that window,
    and each text is measured in pixels as Google Sheets showed them (`CHAR_PX`,
    `HANGUL_PX`): an unwrapped one fits its room, and a wrapped one has a row tall enough
    for its lines (review of #47 piece 12a: characters alone undercounted the width). A
    Korean one-line row is one line tall (owner, 2026-12-05: a Hangul syllable counted
    as two characters made about ten such rows two lines tall)."""
    with labels.language(lang):
        ws = builds.read(lang)[labels.sheet_name(Sheet.GUIDE)]
    last = column_index_from_string(guide.LAST)
    seen = [ws.column_dimensions[get_column_letter(i)].width for i in range(1, last + 1)]
    assert sum(seen) <= WINDOW
    cut, longer = [], set()  # longer: rows with a wrapped text of two lines or more
    wrapped_rows = set()
    for c in (c for row in ws.iter_rows() for c in row if isinstance(c.value, str)):
        assert (c.column or 0) <= last, c.coordinate
        text, scale, row = str(c.value), (c.font.sz or 10) / 10, c.row or 1
        height = ws.row_dimensions[row].height or 15
        if c.alignment.wrap_text:
            if str(c.fill.start_color.rgb)[-6:] != style.PANEL:  # a heading is two lines
                wrapped_rows.add(row)
            room = width_of(ws, c) * WIDTH_PX - PAD_PX
            longest = max(pixels(word, scale) for word in text.split())
            lines = wrapped_lines(text, room, scale)
            if longest > room or lines * LINE_HEIGHT * scale > height:
                cut.append((c.coordinate, text))
            if pixels(text, scale) + pixels(" ") > room:  # one space's margin
                longer.add(row)
        elif c.row != 1:  # the title bar's words sit at its two ends
            need = pixels(text, scale) + PAD_PX
            ends = sum(seen[: (c.column or 1) - 1]) * WIDTH_PX + need
            if need > room_of(ws, c) * WIDTH_PX or ends > sum(seen) * WIDTH_PX:
                cut.append((c.coordinate, text))
    assert cut == []
    one_line = wrapped_rows - longer
    assert {r: ws.row_dimensions[r].height for r in one_line
            if ws.row_dimensions[r].height != guide.ONE_LINE} == {}  # fmt: skip


@pytest.mark.parametrize("lang", labels.LANGS)
def test_the_check_columns_currency_message_is_short_and_the_guide_says_what_to_do(
    lang: str,
) -> None:
    """#110 (owner, 2026-12-05): the message fits the check column (about 18 Hangul or 31
    Latin characters), and a row of the stuck table, named by it, says what to do."""
    with labels.language(lang):
        message, rows = labels.INPUT["need_currency"], list(labels.GUIDE_STUCK_ROWS)
    assert wide(message) <= 36 if lang == "ko" else len(message) <= 31
    topic = message.split(":")[0]
    assert [fix for title, fix in rows if topic in title] != []


@pytest.mark.parametrize("kind", KINDS)
def test_the_apps_script_sections_are_left_out(kind: str, builds: Builds) -> None:
    ws = built(kind, builds)
    below = [c.coordinate for row in ws.iter_rows(min_row=CUT) for c in row if c.value is not None]
    assert below == []
