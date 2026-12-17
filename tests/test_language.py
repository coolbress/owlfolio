"""The template is built in the language asked for, Korean or English (#36).

The words of each language are tables with the same keys: `labels` holds the
Korean ones, `labels_en` the English ones translated so far. A build reads the
table of its language; what is not translated yet stays Korean until the
pieces that translate it.
"""

from __future__ import annotations

import re
from collections.abc import Callable

import pytest
from openpyxl import Workbook
from openpyxl.cell import Cell, MergedCell
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.cell_range import CellRange
from openpyxl.worksheet.worksheet import Worksheet

from owlfolio import sample
from owlfolio.reference import Result, calculate
from owlfolio.sheet import labels, labels_en, layout
from owlfolio.sheet.digest import cells
from owlfolio.sheet.labels import Sheet
from owlfolio.sheet.layout import Check, In
from owlfolio.sheet.workbook import build_workbook
from owlfolio.trades import SHEET_KINDS, Kind, Trade
from shared_builds import Builds, own_build
from test_kind_codes import formulas

#: The English sheet names, in the workbook's order (the check sheet last, in a sample).
ENGLISH_SHEETS = [
    "Dashboard", "Input", "Settings", "Holdings", "Currencies", "Dividends",
    "Rebalance", "Performance", "Guide", "Check", "Trade calc", "Holding calc",
    "Currency calc", "Past rates", "Past closes", "Daily assets", "Weekly assets",
    "Weekly benchmark", "Rates and lists", "App contract",
]  # fmt: skip


@pytest.fixture(scope="module")
def english(builds: Builds) -> Workbook:
    return builds.read("en", sample=True)


def test_an_english_build_names_every_sheet_in_english(english: Workbook) -> None:
    assert sorted(english.sheetnames) == sorted(ENGLISH_SHEETS)


def test_no_formula_of_an_english_build_names_a_korean_sheet(english: Workbook) -> None:
    """A reference to a sheet (`'이름'!` or `이름!`); the words of sentences not yet
    translated may still hold a sheet's Korean name."""
    refs = [f"'{n}'!" for n in labels.SHEET_NAMES.values()] + [
        f"{n}!" for n in labels.SHEET_NAMES.values() if " " not in n
    ]
    found = [(where, ref) for where, f in formulas(english) for ref in refs if ref in f]
    assert found == []


def test_an_english_build_offers_english_types_and_classes(english: Workbook) -> None:
    lists = [str(dv.formula1) for dv in english["Input"].data_validations.dataValidation]
    types = "Deposit,Withdrawal,Buy,Sell,Dividend,Interest,Buy currency,Sell currency,Split"
    assert f'"{types},Fee,Transfer,Return of capital,Merger,Spin-off,Demerger"' in lists
    classes = [str(dv.formula1) for dv in english["Settings"].data_validations.dataValidation]
    assert '"Domestic stocks,Foreign stocks,ETF,Bonds,Options,Other"' in classes


HANGUL = re.compile("[가-힣ㄱ-ㆎ]")


def korean_in(book: Workbook) -> list[tuple[str, str, str]]:
    """Each sheet name, cell value or formula, number format, validation list or message
    and conditional-format formula holding Hangul, on every sheet, with no exception: a
    build holds one language, its alias table included (#36, revised 2026-12-03)."""
    found = [(name, "sheet name", name) for name in book.sheetnames if HANGUL.search(name)]
    for ws in book.worksheets:
        name = ws.title
        texts = [(c.coordinate, f"{c.value or ''} {c.number_format}") for c in cells(ws)]
        texts += [(str(v.sqref), " ".join(str(t) for t in (v.formula1, v.error, v.errorTitle,
                                                             v.prompt, v.promptTitle)))
                  for v in ws.data_validations.dataValidation]  # fmt: skip
        texts += [(str(cf.sqref), f) for cf in ws.conditional_formatting
                  for rule in cf.rules for f in rule.formula]  # fmt: skip
        found += [(name, at, text) for at, text in texts if HANGUL.search(text)]
    return found


@pytest.mark.parametrize("kind", [{}, {"sample": True}, {"edge": True}], ids=str)
def test_no_part_of_an_english_build_holds_korean(kind: dict[str, bool], builds: Builds) -> None:
    """The whole workbook, blank and both samples: sheet names, cells, number formats,
    validations and conditional formats (#36's first criterion)."""
    sample, edge = kind.get("sample", False), kind.get("edge", False)
    built = builds.book("en", sample=sample, edge=edge)
    assert korean_in(built) == []


def test_the_korean_check_finds_korean_in_a_sheet_name_and_a_cell() -> None:
    with own_build():  # its own: it writes Korean into the workbook
        book = build_workbook(lang="en")
    book["Guide"]["Z99"] = "사용법"
    book["Trade calc"].title = "거래"
    assert [(n, at) for n, at, _ in korean_in(book)] == [("거래", "sheet name"), ("Guide", "Z99")]


def test_each_english_sample_word_is_no_wider_than_its_korean_one() -> None:
    """The Korean sample was seen in Google Sheets; a Hangul syllable is about two
    characters wide. A name or an account also shows, through formulas, on narrow
    tiles, so it is no wider; a memo shows only in the input's 18-wide memo column, so
    it may be wider when it still fits there, two characters to spare."""
    examples = (*sample.SAMPLES.values(), sample.EDGE_CASES)
    memos = {t.memo for e in examples for t in e.trades}
    wider = [(ko, en) for ko, en in sample.ENGLISH.items()
             if len(en) > len(ko) + len(HANGUL.findall(ko))
             and not (ko in memos and len(en) + 2 <= 18)]  # fmt: skip
    assert wider == []


@pytest.mark.parametrize("edge", [False, True])
def test_both_languages_check_the_same_quantities_against_the_same_values(
    edge: bool, builds: Builds
) -> None:
    """The check sheet's worked-out values (column B) and the input sheet's numbers and
    dates are the same in both languages: only words were translated."""

    def values(lang: str, sheets: tuple[str, str]) -> tuple[list[object], list[object]]:
        wb = builds.book(lang, edge=edge, sample=True)
        check, inputs = (wb[name] for name in sheets)
        worked: list[object] = [r[1].value for r in check.iter_rows(min_row=5) if r[0].value]
        rows: list[object] = [c.value for row in inputs.iter_rows(min_row=5, max_col=9)
                              for c in row if not isinstance(c.value, str)]  # fmt: skip
        return worked, rows

    english, korean = values("en", ("Check", "Input")), values("ko", ("검증", "입력"))
    assert english == korean
    assert len(english[0]) == (48 if edge else 20)  # the edge's new types since #75


#: A bold heading's word fits a column three characters wider than it: seen in Google
#: Sheets, `Account` showed whole at width 10 and `Quantity` broke there (#36).
WORD_MARGIN = 3
#: A plain Latin line in the input sheets' font, measured in Google Sheets
#: (2026-12-05; the report sheets' smaller text fits tighter, `SPARE`): a character takes
#: about 8.0 pixels, one unit of column width about 7.0, and the cell's padding about 6.
#: `WORD_MARGIN` matches this up to 15 characters and falls short beyond: the guide's
#: 59-character line ran past its column at width 62.
CHAR_PX, WIDTH_PX, PAD_PX = 8.0, 7.0, 6.0
#: A Hangul syllable in the same font, measured in Google Sheets at 100%
#: (2026-12-05, #47 piece 12a): about 11.5 to 12 pixels (`사용법` row 42, 21 syllables and
#: 9 other characters, about 314 pixels). Taken as 13 to keep room; never less, since a
#: wrapped line cut short is worse than a row a line too tall (decided 2026-12-05).
HANGUL_PX = 13.0


def latin_fits(text: str, width: float) -> bool:
    """Whether a plain Latin line stays inside a column `width` wide."""
    return len(text) * CHAR_PX + PAD_PX <= width * WIDTH_PX


#: Points a wrapped heading line takes.
LINE_HEIGHT = 15
#: The heading row of each sheet whose headings are checked.
HEAD_ROWS = {"Input": 4, "Check": 4}


def lines_at(text: str, width: float) -> int:
    """How many lines `text` takes when wrapped at a column `width` characters wide."""
    room, lines = width - WORD_MARGIN, 0
    for part in text.split("\n"):
        used = None
        for word in part.split():
            used = (
                len(word) if used is None or used + 1 + len(word) > room else used + 1 + len(word)
            )
            lines += used == len(word)
    return lines


#: Characters a drop-down's arrow takes beside its choice, on one line.
ARROW = 6


def merged_at(ws: Worksheet, row: int, col: int) -> CellRange | None:
    """The merged range holding the cell at `row`, `col`, if any. Compared by numbers:
    `coordinate in range` parses the coordinate again on every call, which made the
    report-sheet label test the slowest in the run (#98)."""
    inside = (m for m in ws.merged_cells.ranges
              if m.min_row <= row <= m.max_row and m.min_col <= col <= m.max_col)  # fmt: skip
    return next(inside, None)


def width_of(ws: Worksheet, c: Cell | MergedCell) -> float:
    """A cell's width in characters, its merged columns summed."""
    span = merged_at(ws, c.row or 1, c.column or 1) or CellRange(c.coordinate)
    cols = range(span.min_col, span.max_col + 1)
    return sum((ws.column_dimensions[get_column_letter(i)].width for i in cols), 0.0)


def test_every_english_heading_shows_whole(english: Workbook) -> None:
    """No word of a heading is broken across lines, and the row is tall enough for all its
    lines; each choice of a drop-down written as a list shows on one line beside its arrow.
    Headings written by a formula are not read."""
    cut = []
    for name, row in HEAD_ROWS.items():
        ws = english[name]
        for c in ws[row]:
            if not isinstance(c.value, str) or not c.value or c.value.startswith("="):
                continue
            width, height = width_of(ws, c), ws.row_dimensions[row].height
            longest = max(map(len, c.value.split()))
            if longest + WORD_MARGIN > width or lines_at(c.value, width) * LINE_HEIGHT > height:
                cut.append((name, c.coordinate, width, height, c.value))
    for name in HEAD_ROWS:
        ws = english[name]
        for dv in ws.data_validations.dataValidation:
            if dv.type != "list" or not str(dv.formula1).startswith('"'):
                continue
            choices = str(dv.formula1).strip('"').split(",")
            for rng in dv.sqref.ranges:
                width = width_of(ws, ws.cell(rng.min_row, rng.min_col))
                cut += [(name, str(rng), width, 0, w) for w in choices if len(w) + ARROW > width]
    assert cut == []


#: The report sheets whose every label is measured, not only a heading row.
REPORTS = ("Dashboard", "Dividends", "Performance", "Holdings", "Currencies", "Rebalance",
           "Guide")  # fmt: skip
#: A string in a formula that holds a space is text the sheet shows; one without is a
#: code it compares (`dividend`, `INDEXSP:.INX`).
LITERAL = re.compile(r'"((?:[^"]|"")*)"')
#: Columns whose words a formula shows from elsewhere, and the longest such word: the
#: asset class (the holdings calculation's column D, the lists sheet's column J) and the
#: currency (the holdings calculation's column C).
PULLED = {"'Holding calc'!$D": max(labels_en.ASSET_CLASSES.values(), key=len),
          "'Rates and lists'!J": max(labels_en.ASSET_CLASSES.values(), key=len),
          "'Holding calc'!$C": "KRW"}  # fmt: skip
#: Room unwrapped text needs beyond its characters, in column-width units: seen in Google
#: Sheets, `Foreign stocks` (bold, 10pt) lost a letter in width 16 and `Foreign stocks ·
#: USD` (9pt) both ends in width 20, two to spare each; `FX gain: realized + cash`
#: (bold, 9pt) and `Buys - sells - dividends` (9pt) showed whole in 24, 2.4 to spare (#36).
#: The second lost its last letter there on 2026-12-13: `cut_labels` asks for more (#407).
SPARE = 2.4


def shown_in(value: str, number: bool = False) -> list[str]:
    """The text a cell shows: itself, or a formula's strings that hold a space. A formula
    that shows words from elsewhere, in a cell not formatted as a number, shows at the
    longest those words and its strings with a space joined."""
    if not value.startswith("="):
        return [value] if value else []
    shown = [s for s in LITERAL.findall(value) if " " in s.strip()]
    pulled = [word for source, word in PULLED.items() if source in value and not number]
    joins = [s for s in LITERAL.findall(value) if " " in s]
    return [*shown, "".join(pulled + joins)] if pulled else shown


def room_of(ws: Worksheet, c: Cell | MergedCell) -> float:
    """The width an unwrapped text has: its merged span's, or its own and the empty
    columns it runs on over, away from its alignment."""
    if merged_at(ws, c.row or 1, c.column or 1):
        return width_of(ws, c)

    def free(step: int) -> float:
        room, col = 0.0, (c.column or 1) + step
        while col >= 1 and (w := ws.column_dimensions[get_column_letter(col)].width) and w < 100:
            n = ws.cell(c.row or 1, col)
            if n.value or merged_at(ws, c.row or 1, col):
                break
            room, col = room + w, col + step
        return room

    side = {"right": free(-1), "center": 2 * min(free(1), free(-1))}
    return width_of(ws, c) + side.get(c.alignment.horizontal or "left", free(1))


def test_every_english_label_on_the_report_sheets_shows_whole(english: Workbook) -> None:
    """Each text, or a formula's longest shown string, fits at its font size: unwrapped,
    with `SPARE` to spare on each of its lines, and the row tall enough for them;
    wrapped, as a heading does."""
    cut = []
    for name in REPORTS:
        ws = english[name]
        for c in (c for row in ws.iter_rows() for c in row):
            number = any(d in c.number_format for d in "0#")
            shown = shown_in(c.value if isinstance(c.value, str) else "", number)
            # A number format's quoted words show in place of the number (the verdicts).
            shown += LITERAL.findall(str(c.number_format)) if c.value is not None else []
            if not shown:
                continue
            text, scale = max(shown, key=len), (c.font.sz or 10) / 10
            height = ws.row_dimensions[c.row or 1].height or 15
            if c.alignment.wrap_text:
                width = width_of(ws, c) / scale
                fits = max(map(len, text.split())) + WORD_MARGIN <= width and (
                    lines_at(text, width) * LINE_HEIGHT * scale <= height
                )
            else:
                lines = text.split("\n")
                fits = max(map(len, lines)) * scale + SPARE <= room_of(ws, c) and (
                    len(lines) == 1 or len(lines) * LINE_HEIGHT * scale <= height
                )
            if not fits:
                cut.append((name, c.coordinate, text))
    assert cut == []


#: Seen on an English sheet in Google Sheets (2026-12-13, #407): 24 characters (9pt) lost the
#: last in width 24, so more room than `SPARE`; 32 (10pt) lost the last in width 36, and the
#: currency line, over twelve columns of 12, its last word, as `latin_fits` says.
SMALL_SPARE = 2.5


def cut_labels(book: Workbook) -> dict[str, str]:
    """Which of the labels of #407 are longer than their cells show, each at its longest:
    with trades or without, whichever currency the base or the index has."""
    words, notes = labels_en.DASHBOARD, labels_en.LISTS
    own, conv = ((notes[f"note_{k}_pre"] + "KRW" + notes[f"note_{k}_post"])
                 for k in ("own", "conv"))  # fmt: skip
    rate = words["fx_rate"].format(avg="1,300.00", b="KRW", n="100", a="JPY", now="1,450.00")
    fx = f"{words['fx_share']}100.0%{words['is']}{rate}+11.5%{words['fx_end']}"
    ws = book["Dashboard"]
    small = {
        "M40": [f"{words['price_only']} · {x}" for x in (own, conv, notes["note_unknown"])],
        "U4": [words["view_off"] + " " * ARROW],
        "K8": [words["net_in_cash"], words["net_in_stock"]],
    }  # fmt: skip
    cut = {at: text for at, texts in small.items() for text in texts
           if len(text) * 0.9 + SMALL_SPARE > width_of(ws, ws[at])}  # fmt: skip
    for sheet_, at, text in ((ws, "E24", fx), (book["Input"], "M3", labels_en.INPUT["check"])):
        size = (sheet_[at].font.sz or 10) / 10
        if not latin_fits(text, width_of(sheet_, sheet_[at]) / size):
            cut[at] = text
    return cut


def test_the_labels_once_cut_off_show_whole(builds: Builds) -> None:
    """#407: the note over the input sheet's automatic columns, three dashboard cells and
    the dashboard's currency line, on a sheet with trades and on a blank one."""
    for sample_ in (False, True):
        book = builds.read("en", sample=sample_)
        ws = book["Dashboard"]
        assert labels_en.DASHBOARD["fx_end"] in ws["E24"].value
        assert labels_en.DASHBOARD["net_in_stock"] in ws["K8"].value
        assert labels_en.DASHBOARD["price_only"] in ws["M40"].value
        assert ws["U4"].value == labels_en.DASHBOARD["view_off"]
        assert book["Input"]["M3"].value == labels_en.INPUT["check"]
        assert cut_labels(book) == {}


def test_the_korean_cells_beside_them_keep_their_words(builds: Builds) -> None:
    """#407 changes the English words alone."""
    book = builds.read("ko")
    ws = book["대시보드"]
    assert book["입력"]["M3"].value == "자동 확인 · 입력·붙여넣기 금지"
    assert ws["U4"].value == "다른 통화로 보기"
    assert '"매수 - 매도 - 배당"' in ws["K8"].value
    assert '"벤치마크는 배당을 뺀 값 · "' in ws["M40"].value
    assert ").  → 통화·환전 시트" in ws["E24"].value


def shown_amount(value: float, number_format: str) -> str:
    """An amount as its number format shows it, sign included: two decimals after
    `#,##0.00`, none after `#,##0`, with thousands separators."""
    return f"{value:,.2f}" if ".00" in number_format else f"{value:,.0f}"


def test_an_amount_is_shown_with_its_sign() -> None:
    """A minus sign takes a character too (#85's review): `-1,234.50` is nine wide."""
    assert shown_amount(-1234.5, "#,##0.00;-#,##0.00") == "-1,234.50"
    assert shown_amount(-1234.5, "#,##0;-#,##0") == "-1,234"


#: Each example build, by its base: (base, the --sample or --edge-sample flags).
EXAMPLES = (("KRW", {"sample": True}), ("KRW", {"edge": True}), ("USD", {"sample": True}))
#: Today's rate into each base, high, for a buy's shortfall: the dollar example's is
#: converted at it, so its value in dollars is the largest it may show.
TODAY = {"KRW": {"USD": 1500.0, "JPY": 10.0, "EUR": 1700.0, "HKD": 200.0, "CNY": 210.0},
         "USD": {"KRW": 1 / 1000, "JPY": 1 / 100}}  # fmt: skip


def _example(base: str, flags: dict[str, bool]) -> tuple[tuple[Trade, ...], Result]:
    trades = sample.example_for(base, edge=flags.get("edge", False)).trades
    return trades, calculate(trades, base, TODAY[base])


def _cut(ws: Worksheet, row: int, widest: dict[str, list[float]]) -> list[tuple[str, str]]:
    """The columns whose widest value, shown at row `row`'s format and font, does not fit
    with `SPARE` to spare."""
    cut = []
    for col, values in widest.items():
        cell = ws[f"{col}{row}"]
        text = max((shown_amount(v, cell.number_format) for v in values), key=len, default="")
        if len(text) * (cell.font.sz or 10) / 10 + SPARE > (ws.column_dimensions[col].width or 0):
            cut.append((col, text))
    return cut


@pytest.mark.parametrize("lang", labels.LANGS)
@pytest.mark.parametrize(("base", "flags"), EXAMPLES)
def test_the_input_amount_columns_show_the_widest_sample_amount(
    lang: str, base: str, flags: dict[str, bool], builds: Builds
) -> None:
    """The amount, fee and settled amount columns of the input sheet hold every amount an
    example puts in them whole, sign included, at the column's number format and font
    (#84: a deposit of 20,000,000 showed as `20,000,000.`). The settled amount is the
    reference model's value of the row in the base, the value the sheet shows (#47)."""
    ws = builds.book(lang, base=base, **flags)["입력" if lang == "ko" else "Input"]
    trades, result = _example(base, flags)
    widest = {
        In.AMOUNT: [t.amount for t in trades if t.amount],
        In.FEE: [t.fee for t in trades if t.fee],
        Check.NET_KRW: list(result.worth.values()),
    }
    assert _cut(ws, layout.TRADE_FIRST_ROW, widest) == []


@pytest.mark.parametrize("lang", labels.LANGS)
@pytest.mark.parametrize(("base", "flags"), EXAMPLES)
def test_the_exchanges_table_shows_the_widest_sample_amount(
    lang: str, base: str, flags: dict[str, bool], builds: Builds
) -> None:
    """The currency view's exchanges table holds each currency's sums whole: bought, spent,
    sold, received, and the cash held (#47 piece 14: a dollar build cut 1,400,000.00
    bought to `1,400,000.`)."""
    ws = builds.book(lang, base=base, **flags)["통화·환전" if lang == "ko" else "Currencies"]
    trades, result = _example(base, flags)

    def total(kind: Kind, value: Callable[[Trade], float]) -> list[float]:
        sums: dict[str, float] = {}
        for t in (t for t in trades if t.kind is kind):
            sums[t.code or ""] = sums.get(t.code or "", 0) + value(t)
        return list(sums.values())

    widest = {
        "C": total(Kind.FX_BUY, lambda t: t.quantity or 0),
        "D": total(Kind.FX_BUY, lambda t: (t.amount or 0) + (t.fee or 0)),
        "F": total(Kind.FX_SELL, lambda t: t.quantity or 0),
        "G": total(Kind.FX_SELL, lambda t: (t.amount or 0) - (t.fee or 0)),
        "L": [v for cur, v in result.cash.items() if cur != base],
    }
    assert _cut(ws, 19, widest) == []


@pytest.mark.parametrize("lang", labels.LANGS)
def test_the_guide_names_each_sheet_and_type_as_the_workbook_does(lang: str) -> None:
    """The guide's sheet list names the visible sheets in order, its example's types are
    the type list's words, and its field table's headings are the input sheet's."""
    with labels.language(lang):
        sheets = [name for name, _ in labels.GUIDE_SHEETS]
        visible = [labels.sheet_name(s) for s in list(Sheet)[: list(Sheet).index(Sheet.GUIDE)]]
        types = {row[3] for _, rows in labels.GUIDE_EXAMPLES for row in rows}
        kinds = {labels.kind_name(k) for k in SHEET_KINDS}
        # The headings a person sees: the hidden order and ID columns are not taught.
        hidden = {ord(c) - ord("A") for c in In.HIDDEN}
        heads = [h.split("\n")[0] for i, h in enumerate(labels.INPUT_TRADE_HEADS)
                 if i not in hidden]  # fmt: skip
        fields = list(labels.GUIDE_FIELD_HEADS)
    assert sheets == visible
    assert types <= kinds
    assert fields == heads[2:9]


def test_the_english_type_column_fits_its_longest_type(builds: Builds) -> None:
    """The drop-down's arrow takes about six characters of the column (#36: `Sell
    currency` was cut off). A Korean build keeps its width; its digest says so."""
    longest = max(map(len, labels_en.KIND_NAMES.values()))
    width = builds.book("en")["Input"].column_dimensions[In.KIND].width
    assert width >= longest + 6


def test_a_korean_build_is_still_korean(builds: Builds) -> None:
    assert builds.book("ko").sheetnames[:3] == ["대시보드", "입력", "설정"]


def test_an_unknown_language_is_refused_naming_both() -> None:
    with own_build(), pytest.raises(ValueError, match=r"ko or en"):
        build_workbook(lang="fr")


def english_tables() -> list[str]:
    return [name for name in vars(labels_en) if name.isupper()]


@pytest.mark.parametrize("name", english_tables())
def test_each_english_table_has_the_korean_tables_keys(name: str) -> None:
    assert labels.keys_of(getattr(labels_en, name)) == labels.keys_of(getattr(labels, name))


def test_an_english_table_with_no_korean_table_stops_the_build(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(labels_en, "NO_SUCH_TABLE", {"x": "y"}, raising=False)
    with own_build(), pytest.raises(ValueError, match="NO_SUCH_TABLE"):
        build_workbook(lang="en")


def test_a_missing_english_word_stops_the_build(monkeypatch: pytest.MonkeyPatch) -> None:
    short = {k: v for k, v in labels_en.SHEET_NAMES.items() if k != Sheet.GUIDE}
    monkeypatch.setattr(labels_en, "SHEET_NAMES", short)
    with own_build(), pytest.raises(ValueError, match="SHEET_NAMES"):
        build_workbook(lang="en")
