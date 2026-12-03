"""The trade history sheet ("거래 내역"): the trades in date order, read-only (#40).

The input rows stay where they were typed; this sheet shows them sorted.
"""

from __future__ import annotations

from openpyxl.utils import column_index_from_string
from openpyxl.worksheet.datavalidation import DataValidation

from .. import layout, style
from ..context import Build
from ..labels import HISTORY, HISTORY_HEADS, ORDER_NAMES, Order, Sheet, english
from ..layout import Hist, Tx
from ..refs import arr
from ..style import F_KRW, F_LOCAL, F_PRICE, F_QTY
from ..ui import Ui

HEAD_ROW = layout.HISTORY_FIRST_ROW - 1
#: The rows formatted for trades, as many as the input sheet styles.
LAST_ROW = layout.HISTORY_FIRST_ROW + layout.TRADE_ROWS - 1
#: The price column (H) holds 99,999,999.99 whole (#84).
WIDTHS = (2, 13, 10, 15, 16, 18, 10, 16, 12, 13, 13, 26, 7)  # from column A
#: Wider columns in English, so that each heading shows whole in its two lines (#36).
WIDTHS_EN = {"G": 11, "K": 16, "M": 8}
FORMATS = {Hist.DAY: "yyyy-mm-dd", Hist.QTY: F_QTY, Hist.AMOUNT: F_PRICE, Hist.FEE: F_LOCAL,
           Hist.NET_KRW: F_KRW, Hist.REALIZED_KRW: '+#,##0;-#,##0;"-"',
           Hist.INPUT_ROW: "0"}  # fmt: skip
ORDER_ROW = 3
ORDER_CELL = f"{Hist.ACCOUNT}{ORDER_ROW}"  # the reader's choice of order
#: The trades calculation column each history column shows, left to right. That sheet
#: holds the input rows one for one, with the name and the amounts beside them.
SOURCES = (Tx.DAY, Tx.ACCOUNT, Tx.KIND, Tx.CODE, Tx.NAME, Tx.QTY, Tx.AMOUNT, Tx.FEE,
           Tx.NET_KRW, Tx.REALIZED_KRW, Tx.MEMO)  # fmt: skip


def build(ctx: Build) -> None:
    ws = ctx[Sheet.HISTORY]
    edge = column_index_from_string(Hist.INPUT_ROW)  # the last column in use
    style.paint(ws, LAST_ROW, edge)
    style.widths(ws, style.changed(WIDTHS, WIDTHS_EN) if english() else WIDTHS)
    ui = Ui(ws)
    ui.bar(HISTORY["bar"], HISTORY["bar_right"], Hist.DAY, Hist.INPUT_ROW)
    _order_choice(ui)
    ui.cell(f"{Hist.DAY}4", HISTORY["view_only"], color=style.MUTED)
    ui.head(HEAD_ROW, list(zip(_columns(), HISTORY_HEADS, strict=True)))
    _rows(ui)
    ws[f"{Hist.DAY}{layout.HISTORY_FIRST_ROW}"] = _list()
    ws.freeze_panes = f"A{layout.HISTORY_FIRST_ROW}"
    style.trim_right(ws, edge, LAST_ROW)


def _rows(ui: Ui) -> None:
    """Format the rows the list spills into."""
    for r in range(layout.HISTORY_FIRST_ROW, LAST_ROW + 1):
        for col in _columns():
            ui.td(f"{col}{r}", None, FORMATS.get(col))
    col = Hist.REALIZED_KRW
    style.updown(ui.ws, f"{col}{layout.HISTORY_FIRST_ROW}:{col}{LAST_ROW}")


def _list() -> str:
    """The formula that fills the whole list: the trades filtered, then sorted.

    The keys are the date, in the chosen order, then the input row, always upward:
    the calculation's own order within a day, written out so that no tie is left to
    the sort. Not QUERY, which blanks the minority type of a mixed column.

    The two keys ride along as the last columns, named by number: given as ranges of
    their own, one trade would make each a single value, which SORT could read as a
    column number. The date key is then left out; the row key is shown as the last
    column, since the trades calculation holds the input rows one for one from the
    same first row: its row number is the row to correct on the input sheet.
    """
    dates, kinds = layout.trades(Tx.DAY), layout.trades(Tx.KIND)
    # The type column holds codes; the list shows each as this language's name, the
    # alias table's first row for that code.
    aliases = layout.KIND_ALIASES
    words, codes = (layout.column_area(aliases, col) for col in (aliases.first_col,
                                                                  aliases.last_col))  # fmt: skip
    names = {Tx.DAY: "dates", Tx.KIND: f"IFNA(XLOOKUP(kinds,{codes},{words}),kinds)"}
    shown = ",".join(names.get(col) or layout.trades(col) for col in SOURCES)
    # The word in the cell becomes its internal value; anything else reads as newest.
    words = ",".join(f'"{word}","{order}"' for order, word in ORDER_NAMES.items())
    choice = f'SWITCH(${Hist.ACCOUNT}${ORDER_ROW},{words},"{Order.NEWEST}")'
    day_key, row_key = len(SOURCES) + 1, len(SOURCES) + 2
    visible = ",".join([*(str(n) for n in range(1, len(SOURCES) + 1)), str(row_key)])
    return arr(
        f'LET(dates,{dates},kinds,{kinds},keep,((dates<>"")*(kinds<>""))>0,way,{choice},'
        f"IF(SUM(--keep)=0,,CHOOSECOLS(SORT(FILTER(HSTACK({shown},INT(dates),ROW(dates)),keep),"
        f'{day_key},way="{Order.OLDEST}",{row_key},TRUE),{visible})))'
    )


def _order_choice(ui: Ui) -> None:
    """The one cell a reader changes here: newest or oldest first."""
    ui.cell(f"{Hist.DAY}{ORDER_ROW}", HISTORY["order"], bold=True, color=style.ACCENT,
            align="right")  # fmt: skip
    if english():  # `Newest first` and its arrow need the next column too (#36)
        ui.span(f"{ORDER_CELL}:{Hist.KIND}{ORDER_ROW}", value=ORDER_NAMES[Order.NEWEST],
                bold=True, bg=style.HEAD, align="center", border=style.BOX)  # fmt: skip
    else:
        ui.cell(ORDER_CELL, ORDER_NAMES[Order.NEWEST], bold=True, bg=style.HEAD, align="center",
                border=style.BOX)  # fmt: skip
    choices = DataValidation(type="list", formula1='"' + ",".join(ORDER_NAMES.values()) + '"')
    choices.showErrorMessage = True
    choices.add(ORDER_CELL)
    ui.ws.add_data_validation(choices)


def _columns() -> list[str]:
    """The history's column letters, left to right."""
    return [col for name, col in vars(Hist).items() if name.isupper()]
