"""The hidden past-closes sheet ("지난 시세"): the daily closes of the codes held in the history.

The history of total assets reads them (#50). Column A lists every code held in its period,
the ones held now first; the first hundred get two columns each, the day and the close in the
code's currency, oldest first. A day with no close has no row; its reader takes the last row
before it, however old (decided 2026-12-13).
"""

from __future__ import annotations

from .. import layout
from ..context import Build
from ..labels import PAST_CLOSES, Sheet
from ..layout import Hold, Tx
from ..style import F_LOCAL, heads, paint, put, put_arr, title
from .holdings import minor_count
from .past_rates import history

FIRST = layout.PAST_CLOSES.first_row
START = f"${layout.HISTORY_START.col}${layout.HISTORY_START.row}"


def _first_trade(code: str) -> str:
    return f"MINIFS({layout.trades(Tx.DAY)},{layout.trades(Tx.CODE)},{code})"


def _codes() -> str:
    """The codes of known currency held at the end of a day of the history, those held now
    first, each part in the holdings sheet's order.

    One sold out was held in it when its last row, as the code or as a corporate action's old
    one, is later than both the history's first day and its own first row."""
    tc, hc = layout.trades, layout.holdings
    day, code = tc(Tx.DAY), hc(Hold.CODE)
    last = f"MAX(MAXIFS({day},{tc(Tx.CODE)},x),MAXIFS({day},{tc(Tx.CODE2)},x))"
    before = f'MAP(t,LAMBDA(x,IF(x="",0,IF({last}>MAX({START},{_first_trade("x")}),1,0))))'
    # A remainder such as 0.1 + 0.2 - 0.3 leaves is not a holding.
    return (f"IFERROR(LET(t,{code},held,IF(ABS({hc(Hold.QTY)})>0.000000001,1,0),sold,{before},"
            f'keep,(t<>"")*({hc(Hold.CUR)}<>"")*(held+sold)>0,'
            f"SORT(FILTER(t,keep),FILTER(held,keep),FALSE,FILTER({hc(Hold.ROW)},keep),TRUE)),"
            '"")')  # fmt: skip


def _closes(code: str, count: str) -> str:
    """The closes of the code in cell `code`, from a little before its first day in the
    history, so that a first trade on a holiday finds one, divided by the cell `count`."""
    start = f"MAX({START},{_first_trade('c')})-{layout.PAST_RATE_LEAD}"
    return f'LET(c,{code},IF(c="","",LET(s,{start},{history("c", f"/{count}")})))'


def build(ctx: Build) -> None:
    ws, t, area = ctx[Sheet.PAST_CLOSES], PAST_CLOSES, layout.PAST_CLOSES
    paint(ws, FIRST, area.cols + 1)
    title(ws, t["title"], t["sub"])
    first = layout.FIRST_DAY.ref()
    back = f"EDATE(TODAY(),-{12 * layout.HISTORY_YEARS})"
    put(ws, layout.HISTORY_START.a1, f'=IF(N({first})=0,"",MAX({first},{back}))', "yyyy-mm-dd",
        kind="help", bold=True)  # fmt: skip
    heads(ws, {layout.CLOSE_CODES.first_col: t["h_code"]})
    put_arr(ws, f"{layout.CLOSE_CODES.first_col}{FIRST}", _codes())
    row = layout.HISTORY_START.row
    for slot in range(1, layout.CLOSE_SLOTS + 1):
        day, close = layout.past_close_cols(slot)
        code, count = f"${day}${row}", f"${close}${row}"
        listed = f"${layout.CLOSE_CODES.first_col}${FIRST + slot - 1}"
        put(ws, f"{day}{row}", f'={listed}&""', kind="help", bold=True)
        # By what Google says the code's currency is, as today's price is (#93).
        unit = f'IFERROR(GOOGLEFINANCE({code},"currency"),"")'
        put(ws, f"{close}{row}", f'=IF({code}="","",LET(u,{unit},{minor_count("u")}))', "0",
            kind="help")  # fmt: skip
        heads(ws, {day: t["h_day"], close: t["h_close"]})
        put_arr(ws, f"{day}{FIRST}", _closes(code, count), "yyyy-mm-dd")
        put(ws, f"{close}{FIRST}", None, F_LOCAL, kind="help")
    # Makes the rows a full history fills, as on the past-rates sheet.
    put(ws, f"A{area.last_row + 1}", t["end"], kind="help")
