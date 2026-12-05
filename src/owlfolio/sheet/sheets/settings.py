"""The settings sheet ("설정"): ② the ticker settings and ③ target assets and new money (#47).

② the ticker settings table (A:E, its check in F), one row per code a person sets
something for; ③ target assets and new money (H:I); then the codes found in the trades
(K:L), read-only.
The two tables a person writes come first, so that both show in a window about 1,090
pixels wide (#47). The automatic columns (F, K:L) fill from their heading cell, so a
sort of the data rows leaves their formulas in place.

They sat beside the trades on the input sheet until #47 moved them here, so that
filtering the input sheet by a value hides nothing but trades.
"""

from __future__ import annotations

from collections.abc import Sequence

from openpyxl.styles import Border
from openpyxl.utils import column_index_from_string
from openpyxl.worksheet.worksheet import Worksheet

from ... import sample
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
from .inputs import HEAD_HEIGHT_EN, dropdown, headed, written

FIRST = layout.TRADE_FIRST_ROW
HEAD_HEIGHT = 56  # the heading row's, taller in English for its four lines
SLOT_LAST = layout.HOLDING_LAST_ROW
TICKER_LAST = layout.TICKER_LAST_ROW
#: The ticker settings table's columns a person writes, in the order of a sample `Setting`.
SETTING_INPUTS = (Set.CODE, Set.NAME, Set.CLASS, Set.TARGET, Set.MANUAL)
SETTING_FORMATS = {Set.CODE: "@", Set.TARGET: "0.0%", Set.MANUAL: F_PRICE}
#: The widths these columns had beside the trades (S:AD), from column A, with ③ moved
#: before the codes found; wider in English so that a drop-down's choice (`Domestic
#: stocks`) with its arrow shows whole (#36). ③'s English labels are 22 wide: the font is
#: monospaced, `Target assets (USD)` is the longest, and at 20 it lost its last two
#: characters (the headings' margin of 3 is needed); ③'s values still end inside a window
#: about 1,090 pixels wide (owner, 2026-12-05). ③'s English title runs over its two
#: columns into the spacer after them, 8 wide for it: at 8 pixels a character it needs
#: about 302 pixels (#47 piece 12).
WIDTHS = (16, 18, 11, 10, 13, 18, 2, 26, 14, 2, 16, 26)
SPACER = "J"  # between ③ and the codes found
WIDTHS_EN = {Set.CLASS: 21, Set.TARGET: 13, layout.SETTINGS_LABEL_COL: 22, SPACER: 8}
ANCHOR = "G"  # the spacer between the ticker settings and ③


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
        put(ws, f"{Set.CHECK}{r}", None, color=ALERT, bold=True)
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
    """A manual price to type is amber, as a needed trade cell is (#47, owner 2026-12-05):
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
    """A settings row's note: values with no code, its code typed twice, or found in no trade."""
    t = INPUT
    keys = normal_code(f"${Set.CODE}${FIRST}:${Set.CODE}${TICKER_LAST}")
    values = ",".join(f"${c}${FIRST}:${c}${TICKER_LAST}"
                      for c in (Set.NAME, Set.CLASS, Set.TARGET, Set.MANUAL))  # fmt: skip
    held = rows_on(Sheet.HOLDINGS, Hold.CODE, FIRST, SLOT_LAST)
    return arr(
        f"LET(k,{keys},MAP(k,{values},LAMBDA(x,nm,cl,tg,mp,"
        f'IF(x="",IF(nm&cl&tg&mp="",,"{t["need_code"]}"),'
        f'IF(SUMPRODUCT(--(k=x))>1,"{t["twice"]}",'
        f'IF(COUNTIF({held},x)=0,"{t["not_traded"]}",""))))))'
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
    price, cur, written, google = (
        rows_on(Sheet.HOLDINGS, col, FIRST, SLOT_LAST)
        for col in (Hold.PRICE, Hold.CUR, Hold.CUR_SET, Hold.GF_CUR)
    )
    # The currency unknown or guessed first (#38), then a missing price.
    guessed = f'IF(({written}="")*({google}="")>0,"{INPUT["guessed"]}"&{cur}&"  ","")'
    note = (
        f'IF({cur}="","{INPUT["need_currency"]}",{guessed}&IF({price}=0,"{INPUT["no_quote"]}",""))'
    )
    headed(ws, Found.CHECK, arr(f'IF({codes}="",,{note})'))


def _settings(ws: Worksheet, ctx: Build) -> None:
    label = layout.SETTINGS_LABEL_COL
    style.note(ws, f"{label}3", INPUT["settings"], INPUT_FG)
    _head(ws, label, INPUT_SETTINGS_HEADS)
    values = ((layout.GOAL, "goal", sample.GOAL),
              (layout.CONTRIBUTION, "contribution", sample.NEXT_CONTRIBUTION))  # fmt: skip
    for cell, key, value in values:
        put(ws, f"{label}{cell.row}", INPUT[key])
        put(ws, cell.a1, value if ctx.sample else None, F_KRW, kind="input", align="center")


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
