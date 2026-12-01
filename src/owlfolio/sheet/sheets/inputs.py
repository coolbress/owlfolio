"""The input sheet ("입력"): the only sheet a person writes in.

① trades (A:L) with an automatic check beside each row (M:P); ② the ticker
table (R:X), filled from the trades, where only target weights and manual
prices are written; ③ settings (Z:AA). Picking a row's type lights up the cells
it needs and dims the ones it does not use.
"""

from __future__ import annotations

from typing import Literal

from openpyxl.styles import Alignment, Font
from openpyxl.utils import column_index_from_string, get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.dimensions import ColumnDimension
from openpyxl.worksheet.worksheet import Worksheet

from ... import sample
from ...trades import Kind
from .. import layout, style
from ..context import Build
from ..labels import (
    ASSET_CLASSES,
    CURRENCIES,
    INPUT,
    INPUT_SETTINGS_HEADS,
    INPUT_TICKER_HEADS,
    INPUT_TRADE_HEADS,
    MANUAL_FX_SUFFIX,
    Sheet,
    kind_name,
    sheet_name,
)  # fmt: skip
from ..layout import Check, Hold, In, Tick, Tx
from ..refs import any_of, arr, sheet
from ..style import F_FX, F_KRW, F_LOCAL, F_QTY, INPUT_FG, UP, put

FIRST, LAST = layout.TRADE_FIRST_ROW, layout.TRADE_LAST_ROW
SLOT_LAST = layout.HOLDING_LAST_ROW
WIDTHS = (13, 10, 15, 16, 18, 11, 9, 10, 17, 11, 11, 18, 18, 13, 12, 16, 2, 16, 24, 7, 10, 10,
          13, 26, 2, 26, 14)  # fmt: skip
#: Input formats; the code is text so 005930 keeps its zeros.
FORMATS = {In.DAY: "yyyy-mm-dd", In.CODE: "@", In.QTY: F_QTY, In.PRICE: F_LOCAL,
           In.FEE: F_LOCAL, In.RATE: F_FX}  # fmt: skip
CHECK_FORMATS = ((Check.NAME, None), (Check.NET_KRW, F_KRW),
                 (Check.REALIZED_KRW, '+#,##0;-#,##0;"-"'), (Check.MESSAGE, None))  # fmt: skip


def k(kind: Kind) -> str:
    return kind_name(kind)


#: The trade columns a person writes, in order (`layout.TRADE_COLS`).
TRADE_INPUTS = (In.DAY, In.ACCOUNT, In.KIND, In.CODE, In.NAME, In.CLASS, In.CUR, In.QTY,
                In.PRICE, In.FEE, In.RATE, In.MEMO)  # fmt: skip
#: Where each field of a sample `Trade` goes (name and class are written apart).
SAMPLE_COLS = (In.DAY, In.ACCOUNT, In.KIND, In.CODE, In.CUR, In.QTY, In.PRICE, In.FEE,
               In.RATE, In.MEMO)  # fmt: skip


def rows(col: str, last_col: str | None = None) -> str:
    """The styled trade rows of `col` (to `last_col`), as a plain range."""
    return f"{col}{FIRST}:{last_col or col}{LAST}"


def box(col: str) -> str:
    """This sheet's column over the styled trade rows."""
    return f"${col}${FIRST}:${col}${LAST}"


def rows_on(on: Sheet, col: str, first: int, last: int) -> str:
    return f"{sheet(sheet_name(on))}${col}${first}:${col}${last}"


def dropdown(ws: Worksheet, rng: str, source: str, *, strict: bool = True) -> None:
    dv = DataValidation(type="list", formula1=source, allow_blank=True)
    dv.showErrorMessage = strict
    dv.add(rng)
    ws.add_data_validation(dv)


def checked(
    ws: Worksheet, rng: str, kind: Literal["date", "decimal"], low: str, message: str
) -> None:
    dv = DataValidation(type=kind, operator="greaterThanOrEqual", formula1=low, allow_blank=True)
    dv.error, dv.errorTitle, dv.showErrorMessage = message, INPUT["retry"], True
    dv.add(rng)
    ws.add_data_validation(dv)


def _check_message() -> str:
    """The first problem with a trade row, as words in its check column."""
    t = INPUT
    day, kind, code, qty, price = (box(c) for c in (In.DAY, In.KIND, In.CODE, In.QTY, In.PRICE))
    need_code = any_of(kind, k(Kind.BUY), k(Kind.SELL), k(Kind.DIVIDEND), k(Kind.SPLIT))
    need_qty = any_of(kind, *(k(x) for x in (Kind.BUY, Kind.SELL, Kind.FX_BUY, Kind.FX_SELL,
                                             Kind.SPLIT)))  # fmt: skip
    cash = any_of(kind, *(k(x) for x in (Kind.DEPOSIT, Kind.WITHDRAWAL, Kind.DIVIDEND,
                                         Kind.INTEREST)))  # fmt: skip
    fx = any_of(kind, k(Kind.FX_BUY), k(Kind.FX_SELL))
    above = f"${In.DAY}${FIRST - 1}:${In.DAY}${LAST - 1}"
    held = rows_on(Sheet.TRADES, Tx.HELD, FIRST, LAST)
    return (
        f'=ARRAYFORMULA(IF({kind}="",,IF({day}="","{t["need_date"]}",'
        f'IF(ISNUMBER({above})*({day}<{above})>0,"{t["date_order"]}",'
        f'IF({need_code}*({code}="")>0,"{t["need_code"]}",'
        f'IF({need_qty}*({qty}="")>0,"{t["need_qty"]}",'
        f'IF({cash}*({qty}<>"")>0,"{t["no_qty"]}",'
        f'IF(({kind}<>"{k(Kind.SPLIT)}")*({price}="")>0,IF({fx},"{t["rate_in_price"]}",'
        f'IF({cash},"{t["amount_in_price"]}","{t["need_price"]}")),'
        f'IF(ISNUMBER({held})*({held}<0)>0,"{t["short"]}","")))))))))'
    )


def _trades(ws: Worksheet, ctx: Build) -> None:
    style.note(ws, "A3", INPUT["trades"], INPUT_FG)
    style.note(ws, f"{Check.NAME}3", INPUT["check"])
    style.header(ws, 4, 1, INPUT_TRADE_HEADS, height=56)
    centred = {In.KIND, In.CLASS, In.CUR}
    for r in range(FIRST, LAST + 1):
        for col in TRADE_INPUTS:
            c = put(ws, f"{col}{r}", None, FORMATS.get(col), kind="input")
            if col in centred:
                c.alignment = Alignment(horizontal="center")
        for col, fmt in CHECK_FORMATS:
            message = col == Check.MESSAGE
            put(ws, f"{col}{r}", None, fmt, color=UP if message else None, bold=message)
    code, kind = box(In.CODE), box(In.KIND)
    for col, when, source in ((Check.NAME, code, Tx.NAME), (Check.NET_KRW, kind, Tx.NET_KRW),
                              (Check.REALIZED_KRW, kind, Tx.REALIZED_KRW)):  # fmt: skip
        tx = rows_on(Sheet.TRADES, source, FIRST, LAST)
        ws[f"{col}{FIRST}"].value = arr(f'IF({when}="",,{tx})')
    ws[f"{Check.MESSAGE}{FIRST}"].value = _check_message()
    style.updown(ws, f"{Check.REALIZED_KRW}{FIRST}:{Check.REALIZED_KRW}{LAST}")
    styled = INPUT["rows_note"].format(rows=f"{layout.TRADE_ROWS:,}")
    style.note(ws, f"{In.DAY}{LAST + 1}", styled, bold=False)
    d = In.DAY
    late = f'AND(${d}{FIRST + 1}<>"",ISNUMBER(${d}{FIRST}),${d}{FIRST + 1}<${d}{FIRST})'
    ws.conditional_formatting.add(
        f"{d}{FIRST + 1}:{d}{LAST}", style.when(late, style.warn_font(), style.fill(style.WARN))
    )
    _type_hints(ws)
    checked(ws, rows(In.DAY), "date", "36526", INPUT["date_error"])
    checked(ws, rows(In.QTY, In.RATE), "decimal", "0", INPUT["number_error"])
    dropdown(ws, rows(In.KIND), f"={layout.KIND_LIST.ref()}")
    dropdown(ws, rows(In.CUR), f"={layout.CURRENCY_LIST.ref()}")
    dropdown(ws, rows(In.CLASS), '"' + ",".join(ASSET_CLASSES) + '"', strict=False)
    if ctx.sample:
        seen: set[str] = set()
        for i, t in enumerate(sample.TRADES):
            r = FIRST + i
            values = (t.day, t.account, kind_name(t.kind), t.code, t.currency, t.quantity,
                      t.price, t.fee, t.rate, t.memo)  # fmt: skip
            for col, value in zip(SAMPLE_COLS, values, strict=True):
                if value is not None:
                    ws[f"{col}{r}"].value = value
            if t.code in sample.NAMES and t.code not in seen:  # a name once, where it first appears
                ws[f"{In.NAME}{r}"].value = sample.NAMES[t.code]
                seen.add(t.code)


def _type_hints(ws: Worksheet) -> None:
    """Brighten the cells a row's type needs while empty; dim those it does not use."""
    c5 = f"${In.KIND}{FIRST}"

    def is_(*kinds: Kind) -> str:
        return "OR(" + ",".join(f'{c5}="{k(x)}"' for x in kinds) + ")"

    not_stock = is_(Kind.DEPOSIT, Kind.WITHDRAWAL, Kind.INTEREST, Kind.FX_BUY, Kind.FX_SELL)
    dim = (Font(color=style.DIM_FG), style.fill(style.DIM_BG))
    need = style.fill(style.NEED_BG)
    hints: list[tuple[str, str | None, str | None]] = [
        (In.DAY, None, f'{c5}<>""'),
        (In.CODE, not_stock, is_(Kind.BUY, Kind.SELL, Kind.DIVIDEND, Kind.SPLIT)),
        (In.NAME, not_stock, None),
        (In.CLASS, not_stock, None),
        (In.CUR, is_(Kind.SPLIT), None),
        (In.QTY, is_(Kind.DEPOSIT, Kind.WITHDRAWAL, Kind.DIVIDEND, Kind.INTEREST),
         is_(Kind.BUY, Kind.SELL, Kind.FX_BUY, Kind.FX_SELL, Kind.SPLIT)),
        (In.PRICE, is_(Kind.SPLIT), f'AND({c5}<>"",{c5}<>"{k(Kind.SPLIT)}")'),
        (In.FEE, is_(Kind.DEPOSIT, Kind.WITHDRAWAL, Kind.SPLIT), None),
        (In.RATE, is_(Kind.FX_BUY, Kind.FX_SELL, Kind.SPLIT), None),
    ]  # fmt: skip
    for col, unused, needed in hints:
        rng = f"{col}{FIRST}:{col}{LAST}"
        if needed:
            rule = style.when(f'AND({needed},${col}{FIRST}="")', fill=need)
            ws.conditional_formatting.add(rng, rule)
        if unused:
            ws.conditional_formatting.add(rng, style.when(unused, *dim))


def _tickers(ws: Worksheet, ctx: Build) -> None:
    style.note(ws, f"{Tick.CODE}3", INPUT["tickers"], INPUT_FG)
    style.header(ws, 4, column_index_from_string(Tick.CODE), INPUT_TICKER_HEADS, height=56)
    for r in range(FIRST, SLOT_LAST + 1):
        for col in (Tick.CODE, Tick.NAME, Tick.CUR, Tick.CLASS):
            centre = "center" if col in (Tick.CUR, Tick.CLASS) else None
            put(ws, f"{col}{r}", None, bold=col == Tick.CODE, align=centre)
        put(ws, f"{Tick.TARGET}{r}", None, "0.0%", kind="input")
        put(ws, f"{Tick.MANUAL}{r}", None, F_LOCAL, kind="input")
        put(ws, f"{Tick.CHECK}{r}", None, color=UP, bold=True)
    codes = rows_on(Sheet.HOLDINGS, Hold.CODE, FIRST, SLOT_LAST)
    for col, source in ((Tick.CODE, Hold.CODE), (Tick.NAME, Hold.NAME), (Tick.CUR, Hold.CUR),
                        (Tick.CLASS, Hold.CLASS)):  # fmt: skip
        held = rows_on(Sheet.HOLDINGS, source, FIRST, SLOT_LAST)
        ws[f"{col}{FIRST}"].value = arr(f'IF({codes}="",,{held})')
    price = rows_on(Sheet.HOLDINGS, Hold.PRICE, FIRST, SLOT_LAST)
    ws[f"{Tick.CHECK}{FIRST}"].value = arr(
        f'IF({codes}="",,IF({price}=0,"{INPUT["no_quote"]}",""))'
    )
    if ctx.sample:
        for i, target in enumerate(sample.TARGETS):
            ws[f"{Tick.TARGET}{FIRST + i}"].value = target


def _settings(ws: Worksheet, ctx: Build) -> None:
    label = layout.SETTINGS_LABEL_COL
    style.note(ws, f"{label}3", INPUT["settings"], INPUT_FG)
    style.header(ws, 4, column_index_from_string(label), INPUT_SETTINGS_HEADS, height=56)
    values = ((layout.GOAL, "goal", sample.GOAL),
              (layout.CONTRIBUTION, "contribution", sample.NEXT_CONTRIBUTION))  # fmt: skip
    for cell, key, value in values:
        put(ws, f"{label}{cell.row}", INPUT[key])
        put(ws, cell.a1, value if ctx.sample else None, F_KRW, kind="input", align="center")
    style.note(ws, f"{label}{layout.MANUAL_FX.first_row - 1}", INPUT["manual_fx"])
    for i, cur in enumerate(CURRENCIES[1:]):  # won is always 1
        r = layout.MANUAL_FX.first_row + i
        put(ws, f"{label}{r}", f"{cur}{MANUAL_FX_SUFFIX}")  # the currency sheet looks this up
        put(ws, f"{layout.MANUAL_FX.last_col}{r}", None, F_FX, kind="input")


def build(ctx: Build) -> None:
    ws = ctx[Sheet.INPUT]
    edge = column_index_from_string(layout.MANUAL_FX.last_col)  # the last column in use
    style.paint(ws, LAST + 1, edge + 1)
    style.title(ws, INPUT["title"], INPUT["sub"])
    _trades(ws, ctx)
    _tickers(ws, ctx)
    _settings(ws, ctx)
    style.widths(ws, WIDTHS)
    ws.freeze_panes = f"{In.DAY}{FIRST}"
    # Trim to the right only: two wide dark columns, the rest hidden. Rows below stay
    # open for more trades.
    ws.sheet_view.showGridLines = False
    for margin in (edge + 1, edge + 2):
        ws.column_dimensions[get_column_letter(margin)].width = 255
        for r in range(1, LAST + 2):
            ws.cell(r, margin).fill = style.fill(style.BG)
    rest = get_column_letter(edge + 3)
    ws.column_dimensions[rest] = ColumnDimension(ws, index=rest, min=edge + 3, max=16384,
                                                 hidden=True)  # fmt: skip
