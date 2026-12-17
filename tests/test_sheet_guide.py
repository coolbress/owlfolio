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
lines, which moved the cut down by four, and when #47 added two stuck rows
for the shortened exchange messages, which moved it down by two, and when
#132 and #136 reworded the time-zone lines and the row on a price of 0, and
when #146 named the FX result 환차손익, and when #49 added an example row and
a line under the examples, which moved the cut down by two, and when #289 added
a line on what each colour means, which moved it down by one, and when #301 added
a stuck row on the holdings sheet's price mark, which moved it down by one
(docs/builder/port.md lists such changes).
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

import pytest
from openpyxl.utils import column_index_from_string, get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from old_build import KINDS
from owlfolio.money import BASES, base_currency
from owlfolio.sheet import labels, layout, style
from owlfolio.sheet.digest import digest
from owlfolio.sheet.labels import Sheet
from owlfolio.sheet.sheets import guide
from owlfolio.trades import Kind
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
    assert text.count("KRX:005930") == 4  # a buy, a sale, capital back and a transfer (#75)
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


@pytest.mark.parametrize("base", BASES)
@pytest.mark.parametrize("lang", labels.LANGS)
def test_every_line_of_the_guide_shows_inside_a_narrow_window(
    lang: str, base: str, builds: Builds
) -> None:
    """#47 piece 12 (decided 2026-12-05): in a window about 1,090 pixels wide the stuck
    table's long answers were cut at the right edge. The guide now ends inside that window,
    and each text is measured in pixels as Google Sheets showed them (`CHAR_PX`,
    `HANGUL_PX`): an unwrapped one fits its room, and a wrapped one has a row tall enough
    for its lines (review of #47 piece 12a: characters alone undercounted the width). A
    Korean one-line row is one line tall (decided 2026-12-05: a Hangul syllable counted
    as two characters made about ten such rows two lines tall). Every base, since each
    has its own examples (piece 12b)."""
    ws = guide_of(lang, base, builds)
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
    """#110 (decided 2026-12-05): the message fits the check column (about 18 Hangul or 31
    Latin characters), and a row of the stuck table, named by it, says what to do."""
    with labels.language(lang):
        message, rows = labels.INPUT["need_currency"], list(labels.GUIDE_STUCK_ROWS)
    assert wide(message) <= 36 if lang == "ko" else len(message) <= 31
    topic = message.split(":")[0]
    assert [fix for title, fix in rows if topic in title] != []


#: Each base's foreign currency in its examples (decided 2026-12-05, #47 piece 12b): the
#: dollar, or the euro in a dollar build (Google gives no quote for `TYO:7203`), so that no
#: build but the won's names the won.
FOREIGN = {"KRW": "USD", "USD": "EUR", "JPY": "USD", "EUR": "USD"}
#: The won named: its code, its words, an amount in won, or a Korean exchange's code.
WON = re.compile(r"KRW|KRX:|KOSDAQ:|원화|\d원|만 원|\bwon\b|삼성|Samsung")


def guide_of(lang: str, base: str, builds: Builds) -> Worksheet:
    with labels.language(lang):
        ws = builds.read(lang, base=base)[labels.sheet_name(Sheet.GUIDE)]
    assert isinstance(ws, Worksheet)
    return ws


@pytest.mark.parametrize("base", ["USD", "JPY", "EUR"])
@pytest.mark.parametrize("lang", labels.LANGS)
def test_the_start_step_and_the_examples_are_in_the_builds_base(
    lang: str, base: str, builds: Builds
) -> None:
    """#47 piece 12b (decided 2026-12-05): the start step's exchange line and the example
    rows name the base and a foreign currency other than it, never the won."""
    ws = guide_of(lang, base, builds)
    with labels.language(lang):
        head = labels.GUIDE_EXAMPLE_HEADS[0]
        exchange = labels.kind_name(Kind.FX_BUY)
    rows = {ws[f"B{r}"].value: r for r in range(1, ws.max_row + 1)}
    step = str(ws[f"C{rows['3']}"].value)
    first = rows[head] + 1
    examples = [[str(ws.cell(r, c).value or "") for c in range(2, 11)]
                for r in range(first, first + 6)]  # fmt: skip
    text = " ".join([step, *(" ".join(row) for row in examples)])
    assert WON.search(text) is None, text
    assert FOREIGN[base] in step
    money = {"USD": ("낸 달러", "dollars paid"), "JPY": ("낸 엔", "yen paid"),
             "EUR": ("낸 유로", "euros paid")}[base]  # fmt: skip
    assert money[lang == "en"] in step
    [fx] = [row for row in examples if row[3] == exchange]
    assert (fx[4], fx[5]) == (FOREIGN[base], base)
    assert all(row[1].startswith("2026-") for row in examples)


#: Under the yen build's examples (decided 2026-12-05, #136): Google gives no quote for a
#: Tokyo listing, so its price is typed by hand.
TOKYO = {
    "ko": "도쿄 종목(TYO:)은 구글 시세가 오지 않습니다. 설정 시트 ② 종목 설정의 수동 현재가 "
    "칸에 현재가를 손으로 적습니다.",
    "en": "Google gives no quote for Tokyo stocks (TYO:). Type their price by hand in Manual "
    "price, ② on the Settings sheet.",
}


@pytest.mark.parametrize("base", BASES)
@pytest.mark.parametrize("lang", labels.LANGS)
def test_only_the_yen_build_says_under_its_examples_that_tokyo_takes_a_manual_price(
    lang: str, base: str, builds: Builds
) -> None:
    ws = guide_of(lang, base, builds)
    with labels.language(lang):
        head = labels.GUIDE_EXAMPLE_HEADS[0]
    rows = {ws[f"B{r}"].value: r for r in range(1, ws.max_row + 1)}
    # The first line below the example table, its rows each dated in column C.
    below = next(r for r in range(rows[head] + 1, ws.max_row + 1)
                 if not str(ws[f"C{r}"].value or "").startswith("2026-"))  # fmt: skip
    note = str(ws[f"C{below}"].value)
    assert note.startswith("종목코드:" if lang == "ko" else "Code:")
    assert note.endswith(" " + TOKYO[lang]) is (base == "JPY")
    text = " ".join(str(c.value) for row in ws.iter_rows() for c in row if c.value)
    assert (TOKYO[lang] in text) is (base == "JPY")


#: Every build names the markets Google gives no quote for in the stuck table's row on a
#: price of 0 (decided 2026-12-05, #136), and points to the manual price.
#: and says what to do with a delisted code: type 0 as the manual price (#536).
NO_QUOTE = {
    "ko": ("도쿄(TYO:)", "상하이(SHA:)", "싱가포르(SGX:)", "수동 현재가",
           "상장폐지", "0 을 적으면"),
    "en": ("Tokyo (TYO:)", "Shanghai (SHA:)", "Singapore (SGX:)", "manual price",
           "delisted", "type 0 as the manual price"),
}  # fmt: skip


@pytest.mark.parametrize("lang", labels.LANGS)
def test_the_stuck_row_on_a_price_of_0_names_the_markets_with_no_quote(lang: str) -> None:
    with labels.language(lang):
        title = "종목의 현재가가 0 이다" if lang == "ko" else "A code shows a price of 0"
        [fix] = [fix for head, fix in labels.GUIDE_STUCK_ROWS if head == title]
    assert all(word in fix for word in NO_QUOTE[lang]), fix


@pytest.mark.parametrize("lang", labels.LANGS)
def test_the_time_zone_is_where_the_person_lives_seoul_only_as_korea_s(lang: str) -> None:
    """#132 (decided 2026-12-05): every build and both languages ask for the person's own
    time zone, Seoul named only as Korea's; the measured start (Los Angeles, through the
    app's upload) is in docs/builder/calculation-rules.md, not on the sheet."""
    with labels.language(lang):
        lines = (
            [text for _, text, _ in labels.GUIDE_START]
            + [fix for _, fix in labels.GUIDE_STUCK_ROWS]
            + [text for _, text in labels.GUIDE_HOW]
        )
    zone = [text for text in lines if ("시간대" if lang == "ko" else "Time zone") in text]
    assert len(zone) == 3
    for text in zone:
        assert ("사는 곳의 시간대" if lang == "ko" else "where you live") in text, text
        assert ("한국이면" if lang == "ko" else "in Korea") in text, text
        assert "Los Angeles" not in text
        assert "로스앤젤레스" not in text


@pytest.mark.parametrize("lang", labels.LANGS)
def test_the_won_builds_examples_are_the_won_and_the_dollar(lang: str, builds: Builds) -> None:
    """The won build keeps its step and examples word for word: Samsung in won, Apple in
    dollars (piece 12b; review: the guide's digests moved with the stuck rows)."""
    ws = guide_of(lang, "KRW", builds)
    rows = {ws[f"B{r}"].value: r for r in range(1, ws.max_row + 1)}
    step = ws[f"C{rows['3']}"].value
    assert step == (
        "달러로 바꿨다면 구분을 외화 사기로 고르고, 종목 칸에 USD, 수량 칸에 달러 금액, 금액 "
        "칸에 낸 원화를 적습니다." if lang == "ko" else "If you changed won into dollars, pick "
        "Buy currency: USD in Code, the dollars in Quantity, the won paid in Amount."
    )  # fmt: skip
    with labels.language(lang):
        first = rows[labels.GUIDE_EXAMPLE_HEADS[0]] + 1
    # Date, then code, currency, quantity, amount and fees and tax (account and type aside).
    cells = [[ws.cell(r, c).value or "" for c in (3, 6, 7, 8, 9, 10)]
             for r in range(first, first + 7)]  # fmt: skip
    assert cells == [
        ["2026-01-05", "", "", "", "10,000,000", ""],
        ["2026-01-06", "KRX:005930", "", "10", "710,000", "150"],
        ["2026-01-07", "USD", "KRW", "1,000", "1,450,000", ""],
        ["2026-01-08", "AAPL", "", "3", "685.5", "0.1"],
        ["2026-04-15", "AAPL", "", "", "0.78", "0.12"],
        ["2026-05-20", "KRX:005930", "", "5", "400,000", "920"],
        ["2026-06-10", "EUR", "USD", "261", "300", ""],  # #49: dollars into euros, one row
    ]
    deposit = "계좌에 1,000만 원 입금" if lang == "ko" else "Put 10,000,000 KRW in"
    assert ws[f"B{first}"].value == deposit


@pytest.mark.parametrize("base", BASES)
@pytest.mark.parametrize("lang", labels.LANGS)
def test_each_base_shows_an_exchange_between_two_foreign_currencies_and_says_how_it_counts(
    lang: str, base: str, builds: Builds
) -> None:
    """#49 (decided 2026-12-06): one example row per base changes one foreign currency into
    another, the currency received in Code and the one given in Currency; one sentence under
    the examples says so, and that the FX gain or loss comes when the money returns to the
    base (환차손익, as the Korean template says since #146)."""
    with labels.language(lang), base_currency(base):
        rows = labels.guide_examples()
    name = base if lang == "en" else labels.BASE_NAMES[base]
    between = [r for r in rows if r[3] in ("외화 사기", "Buy currency") and r[5] != base]
    assert len(between) == 1
    code, money = between[0][4], between[0][5]
    assert base not in (code, money)
    assert code != money
    ws = guide_of(lang, base, builds)
    texts = [str(c.value) for row in ws.iter_rows(min_col=2, max_col=3) for c in row if c.value]
    sentence = [t for t in texts if ("외화끼리" if lang == "ko" else "two foreign") in t]
    assert len(sentence) == 1
    assert ("환차손익" if lang == "ko" else "FX gain") in sentence[0]
    assert name in sentence[0]
    assert "¤" not in sentence[0]


@pytest.mark.parametrize("base", BASES)
@pytest.mark.parametrize("lang", labels.LANGS)
def test_each_base_shows_one_example_of_each_type_of_75(lang: str, base: str) -> None:
    """#75 (decided 2026-12-08): the table has no To account
    column, so the transfer's description names it; the three corporate actions are the
    same real events in every base, LG's in the won's market too."""
    with labels.language(lang), base_currency(base):
        rows = labels.guide_examples()
        new = (Kind.FEE, Kind.TRANSFER, Kind.RETURN_OF_CAPITAL, Kind.MERGER, Kind.SPIN_OFF,
               Kind.DEMERGER)  # fmt: skip
        of = {kind: [r for r in rows if r[3] == labels.kind_name(kind)] for kind in new}
    assert [len(found) for found in of.values()] == [1] * 6
    [moved], [merger], [spin], [demerger] = (of[kind] for kind in new[1:2] + new[3:])
    assert ("(받는 계좌: ISA)" if lang == "ko" else "(To account: ISA)") in moved[0]
    assert moved[4] in {r[4] for r in rows if r[3] in ("매수", "Buy")}  # a stock bought above
    # Code, currency (the old stock), quantity, amount.
    assert merger[4:8] == ("META", "FB", "10", "10")
    assert spin[4:8] == ("GEV", "GE", "25", "20.26%")
    assert demerger[4:8] == ("KRX:383800", "KRX:003550", "44", "0.088")
    if base != "KRW":  # LG's is the only row that names the won's market or money
        assert [r for r in rows if WON.search(" ".join(r))] == [demerger]


#: The room a check-column message has: column Q's width less a cell's padding.
CHECK_ROOM = 36 * WIDTH_PX - PAD_PX
#: The check column's fixed messages; the ones that follow what was typed are below.
MESSAGES = ("unknown_kind", "need_date", "bad_order", "need_code", "need_currency",
            "fx_currency", "same_code", "need_qty", "need_amount", "short", "same_day",
            "at_today", "dup_id", "dup_id_below", "no_code", "no_cur", "no_qty", "no_amount",
            "no_fee", "no_to")  # fmt: skip


@pytest.mark.parametrize("lang", labels.LANGS)
def test_every_check_message_fits_the_check_column_in_pixels(lang: str) -> None:
    """#110 (decided 2026-12-05, #47 piece 12b): each message the check column shows stays
    inside it, measured as Google Sheets shows it; the one around a typed six-digit code,
    and the one after the base's code, included."""
    with labels.language(lang):
        t = labels.INPUT
        shown = [t[k] for k in MESSAGES]
        shown.append(t["bare_code_start"] + "KRX:005930" + t["bare_code_end"])
        shown.append("USD" + t["fx_base"])
        shown.append(t["mixed_start"] + "GBP" + t["mixed_end"])  # #293
    assert [m for m in shown if pixels(m) > CHECK_ROOM] == []


@pytest.mark.parametrize("lang", labels.LANGS)
def test_what_a_shortened_exchange_message_left_out_is_in_the_stuck_table(lang: str) -> None:
    """#110 (decided 2026-12-05): the exchange messages were shortened; a row of the stuck
    table, named by each, says what to type and that the row is left out of the totals.
    #49 (decided 2026-12-06): `확인: 외화끼리 환전` became `확인: 종목과 통화가 같음`."""
    with labels.language(lang):
        t, rows = labels.INPUT, list(labels.GUIDE_STUCK_ROWS)
        topics = [t["fx_currency"].split(":")[0], t["same_code"].split(":")[0]]
        left_out = "합계에서 뺍니다" if lang == "ko" else "left out of totals"
    # A title names its topic then a comma or nothing (`Code` is in two English titles).
    fixes = [[fix for title, fix in rows if f"{topic}," in title or title.endswith(topic)]
             for topic in topics]  # fmt: skip
    assert [len(f) for f in fixes] == [1, 1]
    assert all(left_out in f[0] for f in fixes)
    assert not [title for title, _ in rows if "외화끼리" in title or "Foreign to" in title]


@pytest.mark.parametrize(
    ("lang", "title", "inside", "below"),
    [
        ("ko", "확인: ID 중복", "새 ID를 줍니다", "옮기"),
        ("en", "Check: Duplicate ID", "gives the copy a new ID", "move"),
    ],
)
def test_the_duplicate_id_entry_names_both_check_messages_and_what_to_do_for_each(
    lang: str, title: str, inside: str, below: str
) -> None:
    """#388 (decided 2026-12-12): a repeated ID inside the trades block gets a new ID from
    the app; one below the block (#385) is moved into it first. The entry names the two
    messages as the check column shows them, so a person who looks one up finds it."""
    with labels.language(lang):
        t, rows = labels.INPUT, list(labels.GUIDE_STUCK_ROWS)
        fixes = [fix for name, fix in rows if name == title]
        assert len(fixes) == 1
        fix = fixes[0]
        assert t["dup_id"] in fix
        assert t["dup_id_below"] in fix
        after_below = fix.split(t["dup_id_below"])[1]
    assert inside in fix
    assert below in after_below


COLOUR_NOTE = {
    "ko": "색의 뜻: 파란 칸은 꼭 적는 칸, 어두운 칸은 적어도 되는 칸, 검은 칸은 비워 두는 "
    "칸입니다. 노랑은 아직 안 적은 꼭 적을 칸, 빨강은 적지 않을 칸에 적은 값입니다.",
    "en": "What the colours mean: blue, fill it in; dark, you may fill it in; black, leave it "
    "empty. Amber is a needed cell still empty; red is a value where none belongs.",
}


@pytest.mark.parametrize("lang", labels.LANGS)
def test_the_line_after_the_type_colouring_says_what_each_colour_means(
    lang: str, builds: Builds
) -> None:
    """#289 (decided 2026-12-10): one line, right after the one on the type's colouring.
    That it shows whole is `test_every_line_of_the_guide_shows_inside_a_narrow_window`."""
    ws = guide_of(lang, "KRW", builds)
    texts = [ws[f"C{r}"].value for r in range(1, layout.GD_LAST_ROW + 1)]
    with labels.language(lang):
        after = texts.index(labels.GUIDE["field_note"]) + 1
    assert texts[after] == COLOUR_NOTE[lang]


@pytest.mark.parametrize("kind", KINDS)
def test_the_apps_script_sections_are_left_out(kind: str, builds: Builds) -> None:
    ws = built(kind, builds)
    below = [c.coordinate for row in ws.iter_rows(min_row=CUT) for c in row if c.value is not None]
    assert below == []
