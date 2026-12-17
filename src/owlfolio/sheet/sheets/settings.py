"""The settings sheet ("설정"): ② the ticker settings and ③ target assets and new money (#47).

② the ticker settings table (A:E, the manual price's date in F, its check in G), one row
per code a person sets something for; ③ target assets and new money (I:J); then the codes
found in the trades (L:M), read-only.
The two tables a person writes come first (#47). ② shows in a window about 1,090 pixels
wide, and ③'s labels with it; its values need one about 1,200 wide in English since the
date's column (decided 2026-12-08, #154). The automatic columns (G, L:M) fill from their
heading cell, so a sort of the data rows leaves their formulas in place.

They sat beside the trades on the input sheet until #47 moved them here, so that
filtering the input sheet by a value hides nothing but trades.
"""

from __future__ import annotations

from collections.abc import Sequence

from openpyxl.styles import Alignment, Border
from openpyxl.utils import column_index_from_string
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.worksheet import Worksheet

from .. import layout, style
from ..context import Build
from ..labels import (
    INPUT,
    INPUT_FOUND_HEADS,
    INPUT_SETTINGS_HEADS,
    INPUT_TICKER_HEADS,
    AssetClass,
    Sheet,
    class_name,
    english,
    sheet_name,
)  # fmt: skip
from ..layout import Found, Hold, Set
from ..refs import arr, normal_code, sheet, text
from ..style import ALERT, F_KRW, F_PRICE, INPUT_FG, put
from .inputs import checked, dropdown, headed, written

FIRST = layout.TRADE_FIRST_ROW
#: The switch's label wraps in the label column, up to five lines in English. Row 7 is also a
#: row of the ticker table, so the label is merged down over this many rows (the empty
#: cells below it) instead of making that row taller than its neighbours (#182, #466).
SAVE_RATES_LABEL_ROWS = 6
HEAD_HEIGHT, HEAD_HEIGHT_EN = 56, 60  # the heading row's, taller in English for its four lines
SLOT_LAST = layout.HOLDING_LAST_ROW
TICKER_LAST = layout.TICKER_LAST_ROW
#: The ticker settings table's columns a person writes, in the order of a sample `Setting`.
SETTING_INPUTS = (Set.CODE, Set.NAME, Set.CLASS, Set.TARGET, Set.MANUAL)
SETTING_FORMATS = {Set.CODE: "@", Set.TARGET: "0.0%", Set.MANUAL: F_PRICE}
#: The widths these columns had beside the trades (S:AD), from column A, with ③ moved
#: before the codes found; wider in English so that a drop-down's choice (`Domestic
#: stocks`) with its arrow shows whole (#36). ③'s English labels are 22 wide: the font is
#: monospaced, `Target assets (USD)` is the longest, and at 20 it lost its last two
#: characters (the headings' margin of 3 is needed). The date's column (F) is 16, for
#: `(수동 현재가)` and that margin (#154). ③'s English title runs over its two
#: columns into the spacer after them, 8 wide for it: at 8 pixels a character it needs
#: about 302 pixels (#47 piece 12). The check column (G) holds its longest note whole
#: (#263, seen in Google Sheets 2026-12-10): on rows 5 to 7 ③'s labels sit two columns to the
#: right, so a note cannot run over into empty cells. It is 23 in Korean, where the table
#: still ends inside the window; in English it stays 18, the window's limit (`WIDE` in
#: `tests/test_input_filter.py`), so the English date note is 15 characters.
WIDTHS = (16, 18, 11, 10, 13, 16, 23, 2, 26, 14, 2, 16, 26)
SPACER = "K"  # between ③ and the codes found
WIDTHS_EN = {Set.CLASS: 21, Set.TARGET: 13, Set.CHECK: 18, layout.SETTINGS_LABEL_COL: 22,
             SPACER: 8}  # fmt: skip
ANCHOR = "H"  # the spacer between the ticker settings and ③


def rows_on(on: Sheet, col: str, first: int, last: int) -> str:
    return f"{sheet(sheet_name(on))}${col}${first}:${col}${last}"


def _head(ws: Worksheet, col: str, heads: Sequence[str]) -> None:
    """A table's headings in row 4, from column `col`."""
    height = HEAD_HEIGHT_EN if english() else HEAD_HEIGHT
    style.header(ws, 4, column_index_from_string(col), heads, height=height)


def _tickers(ws: Worksheet, ctx: Build) -> None:
    """The ticker settings table, keyed by the code typed in its first column."""
    style.note(ws, f"{Set.CODE}3", INPUT["tickers"], INPUT_FG)
    _head(ws, Set.CODE, INPUT_TICKER_HEADS)
    for r in range(FIRST, TICKER_LAST + 1):
        for col in SETTING_INPUTS:
            centre = "center" if col == Set.CLASS else None
            put(ws, f"{col}{r}", None, SETTING_FORMATS.get(col), kind="input", align=centre)
        put(ws, f"{Set.PRICE_DATE}{r}", None, "yyyy-mm-dd", kind="input")
        put(ws, f"{Set.CHECK}{r}", None, color=ALERT, bold=True)
    dates = f"{Set.PRICE_DATE}{FIRST}:{Set.PRICE_DATE}{TICKER_LAST}"
    checked(ws, dates, "date", "36526", INPUT["date_error"])  # from 2000, as a trade's day
    classes = f"{Set.CLASS}{FIRST}:{Set.CLASS}{TICKER_LAST}"
    dropdown(ws, classes, written(map(class_name, AssetClass)), strict=False)
    headed(ws, Set.CHECK, _setting_check())
    _no_quote(ws)
    if ctx.sample:
        for i, setting in enumerate(ctx.example.settings):
            for col, value in zip(SETTING_INPUTS, setting, strict=True):
                if value is not None:
                    ws[f"{col}{FIRST + i}"].value = value
    _found(ws)


def _no_quote(ws: Worksheet) -> None:
    """A manual price to type is amber, as a needed trade cell is (#47, decided 2026-12-05):
    while it is empty and its code's price on the holdings calculation is 0, which with no
    manual price means no quote and no saved price. A code not held shows no colour."""
    code, manual = f"${Set.CODE}{FIRST}", f"${Set.MANUAL}{FIRST}"
    held, price = (f'INDIRECT("{text(layout.column_area(layout.HOLDING_READ, c))}")'
                   for c in (Hold.CODE, Hold.PRICE))  # fmt: skip
    found = f"IFERROR(INDEX({price},MATCH({normal_code(code)},{held},0)),1)"
    ws.conditional_formatting.add(
        f"{Set.MANUAL}{FIRST}:{Set.MANUAL}{TICKER_LAST}",
        style.when(f'AND({code}<>"",{manual}="",{found}=0)', fill=style.fill(style.NEED_BG)),
    )


def _setting_check() -> str:
    """A settings row's note: values with no code, its code typed twice, or found in no trade.
    A manual price with no date is not noted: the date is optional (#154). A manual price
    that is itself a date is noted first (#263, decided 2026-12-10), the cell not refusing
    it so a pasted one is caught too."""
    t = INPUT
    keys = normal_code(f"${Set.CODE}${FIRST}:${Set.CODE}${TICKER_LAST}")
    values = ",".join(f"${c}${FIRST}:${c}${TICKER_LAST}"
                      for c in (Set.NAME, Set.CLASS, Set.TARGET, Set.MANUAL,
                                Set.PRICE_DATE))  # fmt: skip
    held = rows_on(Sheet.HOLDINGS, Hold.CODE, FIRST, SLOT_LAST)
    return arr(
        f"LET(k,{keys},MAP(k,{values},LAMBDA(x,nm,cl,tg,mp,pd,"
        f'IF(ISDATE(mp),"{t["price_date_typed"]}",'
        f'IF(x="",IF(nm&cl&tg&mp&pd="",,"{t["need_code"]}"),'
        f'IF(SUMPRODUCT(--(k=x))>1,"{t["twice"]}",'
        f'IF(COUNTIF({held},x)=0,"{t["not_traded"]}","")))))))'
    )


def _found(ws: Worksheet) -> None:
    """The codes found in the trades, read-only, and a note where one has no price."""
    style.note(ws, f"{Found.CODE}3", INPUT["found"])
    _head(ws, Found.CODE, INPUT_FOUND_HEADS)
    for r in range(FIRST, TICKER_LAST + 1):
        put(ws, f"{Found.CODE}{r}", None, bold=True)
        put(ws, f"{Found.CHECK}{r}", None, color=ALERT, bold=True)
    codes = rows_on(Sheet.HOLDINGS, Hold.CODE, FIRST, SLOT_LAST)
    headed(ws, Found.CODE, arr(f'IF({codes}="",,{codes})'))
    price, cur, written, google, typed = (
        rows_on(Sheet.HOLDINGS, col, FIRST, SLOT_LAST)
        for col in (Hold.PRICE, Hold.CUR, Hold.CUR_SET, Hold.GF_CUR, Hold.MANUAL)
    )
    # The currency unknown or guessed first (#38), then a missing price; a typed price, 0
    # too, is not missing (#536).
    guessed = f'IF(({written}="")*({google}="")>0,"{INPUT["guessed"]}"&{cur}&"  ","")'
    missing = f'IF(({price}=0)*({typed}="")>0,"{INPUT["no_quote"]}","")'
    note = f'IF({cur}="","{INPUT["need_currency"]}",{guessed}&{missing})'
    headed(ws, Found.CHECK, arr(f'IF({codes}="",,{note})'))


def _settings(ws: Worksheet, ctx: Build) -> None:
    label = layout.SETTINGS_LABEL_COL
    style.note(ws, f"{label}3", INPUT["settings"], INPUT_FG)
    _head(ws, label, INPUT_SETTINGS_HEADS)
    values = ((layout.GOAL, "goal", ctx.example.goal),
              (layout.CONTRIBUTION, "contribution", ctx.example.contribution))  # fmt: skip
    for cell, key, value in values:
        put(ws, f"{label}{cell.row}", INPUT[key])
        put(ws, cell.a1, value if ctx.sample else None, F_KRW, kind="input", align="center")
    # The saved-rates switch (#182): a boolean, true in every build, and only true or false.
    save = layout.SAVE_RATES
    text_cell = put(ws, f"{label}{save.row}", INPUT["save_rates"])
    text_cell.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
    last = save.row + SAVE_RATES_LABEL_ROWS - 1
    ws.merge_cells(f"{label}{save.row}:{label}{last}")
    put(ws, save.a1, True, kind="input", align="center")
    dropdown(ws, save.a1, written(("TRUE", "FALSE")), strict=True)
    _risk_free(ws)


def _risk_free(ws: Worksheet) -> None:
    """The rate Sharpe counts above (#496): a number from -100% to 100%, 3% in a new build.
    Its label is merged down like the switch's, so the rows of the ticker table keep
    their height."""
    cell, label = layout.RISK_FREE, layout.SETTINGS_LABEL_COL
    text_cell = put(ws, f"{label}{cell.row}", INPUT["risk_free"])
    text_cell.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
    ws.merge_cells(f"{label}{cell.row}:{label}{cell.row + SAVE_RATES_LABEL_ROWS - 1}")
    put(ws, cell.a1, layout.RISK_FREE_DEFAULT, "0.0%", kind="input", align="center")
    rule = DataValidation(type="decimal", operator="between", formula1="-1", formula2="1",
                          allow_blank=True)  # fmt: skip
    rule.error, rule.errorTitle, rule.showErrorMessage = (
        INPUT["risk_free_wrong"], INPUT["retry"], True)  # fmt: skip
    rule.add(cell.a1)
    ws.add_data_validation(rule)


def build(ctx: Build) -> None:
    ws = ctx[Sheet.SETTINGS]
    edge = column_index_from_string(Found.CHECK)  # the last column in use
    style.paint(ws, TICKER_LAST, edge + 1)
    style.title(ws, INPUT["settings_title"], INPUT["settings_sub"])
    _tickers(ws, ctx)
    _settings(ws, ctx)
    # One value in the ground's own colour on the last styled row, in the spacer column,
    # so an import keeps every styled row above it, as on the input sheet (#62).
    anchor = put(ws, f"{ANCHOR}{TICKER_LAST}", ".", color=style.BG, border=Border())
    anchor.fill = style.fill(style.BG)
    style.widths(ws, style.changed(WIDTHS, WIDTHS_EN) if english() else WIDTHS)
    ws.freeze_panes = f"A{FIRST}"
    style.trim_right(ws, edge, TICKER_LAST)
