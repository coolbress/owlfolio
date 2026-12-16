"""Ticker settings are matched to tickers by code, never by row (#34).

What should happen: when I set a 20% target for a code and later type an older
trade for another ticker, the 20% is still on that code. The settings live in
one table on the settings sheet whose first column is the code; everything that
reads a setting looks it up by that code.
"""

from __future__ import annotations

import re

import pytest
from openpyxl import Workbook

from owlfolio.sheet import labels, labels_en, layout, style
from owlfolio.sheet.context import new_build
from owlfolio.sheet.digest import cells
from owlfolio.sheet.labels import Sheet, sheet_name
from owlfolio.sheet.layout import Hold, Set
from owlfolio.sheet.refs import down, normal_code, sheet
from owlfolio.sheet.sheets import inputs, rebalance, settings
from shared_builds import Builds
from test_language import PAD_PX, WIDTH_PX, lines_at
from test_sheet_guide import pixels

TABLE = layout.TICKER_SETTINGS

#: The sample's settings, from the old sample's names and first-appearance targets.
SAMPLE = {
    "KRX:005930": ("삼성전자", None, 0.25, None),
    "NASDAQ:AAPL": (None, None, 0.15, None),
    "NASDAQ:NVDA": ("엔비디아", None, 0.15, None),
    "KRX:000660": ("SK하이닉스", None, 0.15, None),
    "NYSEARCA:SCHD": ("슈왑 미국 배당 ETF", None, 0.15, None),
    "NASDAQ:QQQ": (None, None, 0.10, None),
}


@pytest.mark.parametrize("seed", [None, 1, 2, 3])
def test_the_sample_settings_stay_with_their_codes_in_any_trade_order(seed: int | None) -> None:
    ctx = new_build(sample=True, shuffle=seed)
    inputs.build(ctx)
    settings.build(ctx)
    ws = ctx[Sheet.SETTINGS]
    got = {}
    for r in range(TABLE.first_row, TABLE.last_row + 1):
        code = ws[f"{Set.CODE}{r}"].value
        if code is not None:
            got[code] = tuple(ws[f"{c}{r}"].value for c in (Set.NAME, Set.CLASS, Set.TARGET,
                                                             Set.MANUAL))  # fmt: skip
    assert got == SAMPLE


def _formulas(wb: Workbook) -> dict[tuple[str, str], str]:
    return {
        (ws.title, c.coordinate): c.value
        for ws in wb.worksheets
        for c in cells(ws)
        if isinstance(c.value, str) and c.value.startswith("=")
    }


def test_every_setting_is_read_by_a_lookup_on_the_code(builds: Builds) -> None:
    """No formula pairs a setting with a ticker by row: each goes through the code's match."""
    formulas = _formulas(builds.book("ko", sample=True))
    holdings = sheet_name(Sheet.HOLDINGS)
    readers = {
        where
        for where, f in formulas.items()
        for col in (Set.NAME, Set.CLASS, Set.TARGET, Set.MANUAL)
        if layout.settings(col) in f
    }
    first = layout.HOLDING_FIRST_ROW
    lookups = {Hold.NAME_SET: Set.NAME, Hold.CLASS_SET: Set.CLASS, Hold.MANUAL: Set.MANUAL,
               Hold.TARGET: Set.TARGET}  # fmt: skip
    assert readers == {(holdings, f"{col}{first}") for col in lookups}
    found = down(Hold.SET_ROW, first)
    for col, source in lookups.items():
        f = formulas[(holdings, f"{col}{first}")]
        assert f"MAP({found},LAMBDA(i," in f
        assert f"INDEX({layout.settings(source)},i)" in f
    match = formulas[(holdings, f"{Hold.SET_ROW}{first}")]
    assert f"MAP({down(Hold.CODE, first)},LAMBDA(t," in match
    assert f"MATCH(t,{normal_code(layout.settings(Set.CODE))},0)" in match
    # Nothing reads a settings column whole, to pick a row by offset as the old target did.
    cols = "|".join((Set.CODE, Set.NAME, Set.CLASS, Set.TARGET, Set.MANUAL))
    whole = re.compile(rf"{re.escape(sheet(sheet_name(Sheet.SETTINGS)))}\$({cols}):")
    assert [w for w, f in formulas.items() if whole.search(f)] == []


def test_the_rebalance_target_is_the_holdings_rows_target() -> None:
    ctx = new_build()
    rebalance.build(ctx)
    ws = ctx[Sheet.REBALANCE]
    # The name and the target come from the same holdings row, the one the row picks (#299).
    for r in (layout.RB_VERDICT.first_row, layout.RB_VERDICT.last_row):
        pick = f"${rebalance.PICK}{r})"
        assert f"INDEX({layout.holdings(Hold.NAME)},{pick}" in str(ws[f"B{r}"].value)
        assert f"INDEX({layout.holdings(Hold.TARGET)},{pick}" in str(ws[f"F{r}"].value)


@pytest.mark.parametrize(
    ("lang", "heading"),
    [("ko", "가격 날짜\n(수동 현재가)"), ("en", "Price date\n(manual price)")],
)
def test_each_settings_row_has_an_empty_date_cell_for_its_manual_price(
    builds: Builds, lang: str, heading: str
) -> None:
    """#154: the day a typed price was typed, stored and shown only, beside the price."""
    wb = builds.read(lang)
    on, a1 = str(wb.defined_names["owl_manual_price_dates"].attr_text).rsplit("!", 1)
    ws = wb[on.strip("'")]
    first, last = TABLE.first_row, TABLE.last_row
    assert a1.replace("$", "") == f"F{first}:F{last}"
    assert ws[f"F{first - 1}"].value == heading
    cells = [cell for (cell,) in ws[f"F{first}:F{last}"]]
    assert {(c.value, c.number_format) for c in cells} == {(None, "yyyy-mm-dd")}
    [rule] = [d for d in ws.data_validations.dataValidation if f"F{first}" in d.sqref]
    assert (rule.type, str(rule.sqref)) == ("date", f"F{first}:F{last}")


def test_the_history_and_the_holdings_mark_read_the_manual_price_date(builds: Builds) -> None:
    """#154: no value of today rests on it. The history counts the price from it (#50), as the
    warning naming the codes it counts at cost does, and the holdings view's mark beside the
    price (#301) shows the date as words."""
    column, history = layout.settings(Set.PRICE_DATE), sheet_name(Sheet.DAILY_ASSETS)
    formulas = _formulas(builds.book("ko", sample=True))
    readers = {at: f for at, f in formulas.items() if column in f and at[0] != history}
    del readers[sheet_name(Sheet.LISTS), "B36"]  # the warning
    held = layout.HV_BLOCK  # any row of it can be a held code (#347)
    view = sheet_name(Sheet.HOLDINGS_VIEW)
    rows = range(held.first_row, held.last_row + 1)
    assert set(readers) == {(view, f"F{r}") for r in rows}  # "today", fifth since #347
    for f in readers.values():
        assert f.count(column) == 1
        # Read into d, which is only tested and shown.
        assert f"LET(d,IFERROR(INDEX({column}," in f
        assert f.count("d)") == 1
        assert '),""),IF(ISNUMBER(d)," "&TEXT(d,"yyyy-mm-dd"),""))' in f


def test_a_settings_row_with_values_but_no_code_is_flagged() -> None:
    """A target typed on a row without a code is read by nothing, so the row says why."""
    ctx = new_build()
    settings.build(ctx)
    check = str(ctx[Sheet.SETTINGS][f"{Set.CHECK}{TABLE.first_row - 1}"].value)  # heading row
    rows = [f"${c}${TABLE.first_row}:${c}${TABLE.last_row}"
            for c in (Set.NAME, Set.CLASS, Set.TARGET, Set.MANUAL, Set.PRICE_DATE)]  # fmt: skip
    assert f"MAP(k,{','.join(rows)},LAMBDA(x,nm,cl,tg,mp,pd," in check
    assert 'IF(x="",IF(nm&cl&tg&mp&pd="",,"종목코드 필요"),' in check
    # A price with no date is not flagged (#154): the date counts for a missing code only.
    assert check.count("pd") == 2


@pytest.mark.parametrize(
    ("lang", "note"),
    [("ko", "수동 현재가가 날짜 같음"), ("en", "Price is a date")],
)
def test_a_settings_row_whose_manual_price_is_a_date_says_so(lang: str, note: str) -> None:
    """#263 (decided 2026-12-10): a date typed or pasted in the manual price is noted in the
    row's check, with or without a code, and the cell does not refuse it."""
    with labels.language(lang):
        ctx = new_build()
        settings.build(ctx)
    ws = ctx[Sheet.SETTINGS]
    check = str(ws[f"{Set.CHECK}{TABLE.first_row - 1}"].value)
    assert f'IF(ISDATE(mp),"{note}",IF(x="",' in check
    manual = f"{Set.MANUAL}{TABLE.first_row}"
    assert not [d for d in ws.data_validations.dataValidation if manual in d.sqref]


@pytest.mark.parametrize("lang", labels.LANGS)
def test_every_ticker_check_note_fits_its_column_without_running_over(
    builds: Builds, lang: str
) -> None:
    """#263 (seen in Google Sheets 2026-12-10): on rows 5 to 7 the ③ labels sit two columns to
    the right, so a note cannot run over into empty cells and was cut at the column's width.
    Each note fits the check column's own width, measured as Google Sheets shows it. #306
    (decided 2026-12-11): English `Not in trades`, shortened to fit, is measured with the rest."""
    with labels.language(lang):
        ws = builds.read(lang)[sheet_name(Sheet.SETTINGS)]
        t = labels.INPUT
        notes = [t[k] for k in ("need_code", "twice", "price_date_typed", "not_traded")]
    room = float(ws.column_dimensions[Set.CHECK].width) * WIDTH_PX - PAD_PX
    assert [n for n in notes if pixels(n) > room] == []


def test_a_manual_price_cell_is_amber_while_its_code_has_no_quote() -> None:
    """#47 (decided 2026-12-05): a settings row's manual price, while empty, is amber when its
    code's price on the holdings calculation is 0, which with no manual price means no
    quote and no saved price. Only rows that exist; a code not held shows no colour."""
    ctx = new_build()
    settings.build(ctx)
    ws = ctx[Sheet.SETTINGS]
    first, last = TABLE.first_row, TABLE.last_row
    rules = [r for cf in ws.conditional_formatting
             if str(cf.sqref) == f"{Set.MANUAL}{first}:{Set.MANUAL}{last}"
             for r in cf.rules]  # fmt: skip
    assert len(rules) == 1
    assert rules[0].dxf.fill.fgColor.rgb[-6:] == style.NEED_BG
    formula = rules[0].formula[0]
    assert f'${Set.CODE}{first}<>""' in formula
    assert f'${Set.MANUAL}{first}=""' in formula
    for col in (Hold.CODE, Hold.PRICE):
        assert f'INDIRECT("{layout.column_area(layout.HOLDING_READ, col)}")' in formula
    assert formula.endswith("=0)")


def test_the_trade_rows_have_twelve_columns_and_no_name_or_class(builds: Builds) -> None:
    """Ten for #34; #47 added the hidden order and ID columns."""
    assert (layout.TRADE_COLS.first_col, layout.TRADE_COLS.last_col) == ("A", "L")
    ws = builds.alone(inputs.build, sample=True)[Sheet.INPUT]
    heads = [ws.cell(4, c).value for c in range(1, layout.TRADE_COLS.cols + 1)]
    assert not any("종목명" in str(h) or "자산군" in str(h) for h in heads)


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_saved_rates_label_is_merged_down_and_no_ticker_row_is_taller(
    lang: str, builds: Builds
) -> None:
    """#466: the label's height comes from the rows it is merged over, not from row 7, which
    is also a row of the ticker table. The label, its switch and every address stay."""
    names = labels_en.SHEET_NAMES if lang == "en" else labels.SHEET_NAMES
    ws = builds.read(lang)[names[Sheet.SETTINGS]]
    col, save, rows = layout.SETTINGS_LABEL_COL, layout.SAVE_RATES, settings.SAVE_RATES_LABEL_ROWS
    ticker_rows = range(layout.TRADE_FIRST_ROW, layout.TICKER_LAST_ROW + 1)
    assert len({ws.row_dimensions[r].height for r in ticker_rows}) == 1
    merged = [str(m) for m in ws.merged_cells.ranges]
    free = layout.RISK_FREE.row  # #496: the rate's label is merged down the same way
    assert merged == [f"{col}{r}:{col}{r + rows - 1}" for r in (save.row, free)]
    assert lines_at(str(ws[f"{col}{free}"].value), ws.column_dimensions[col].width) <= rows
    label = str(ws[f"{col}{save.row}"].value)
    assert label
    assert ws[save.a1].value is True
    assert lines_at(label, ws.column_dimensions[col].width) <= rows
