"""The hidden past-closes sheet ("지난 시세"): the daily closes of the codes held in the history.

The history of total assets reads them (#50). Column A lists every code held in its period,
the ones held now first; the first hundred get the day their closes start beside them, then two
columns each, the day and the close in the code's currency, oldest first. A day with no
close has no row; its reader takes the last row before it, however old (decided 2026-12-13).
"""

from __future__ import annotations

from .. import layout
from ..context import Build
from ..labels import PAST_CLOSES, SHORT, Sheet
from ..layout import Hold, Set, Tx
from ..refs import Later
from ..short import NAMED
from ..style import F_LOCAL, column_format, heads, paint, put, put_arr, title
from .holdings import minor_count
from .past_rates import history

FIRST = layout.PAST_CLOSES.first_row
START = f"${layout.HISTORY_START.col}${layout.HISTORY_START.row}"


def _changed(of: str, code: str, change: str) -> str:
    """`of` (MINIFS or MAXIFS) the days on which the shares of code `x` changed: a dividend
    or a row the totals leave out changes none."""
    tc = layout.trades
    return f'{of}({tc(Tx.DAY)},{tc(code)},x,{tc(change)},"<>0")'


FIRST_CHANGE = Later(lambda: _changed("MINIFS", Tx.CODE, Tx.QTY_CHANGE))


def _codes() -> str:
    """The codes of known currency held at the end of a day of the history, those held now
    first, each part in the holdings sheet's order.

    One sold out was held in it when its shares last changed, as the code or as a corporate
    action's old one, later than the history's first day and than when they first did."""
    hc = layout.holdings
    code = hc(Hold.CODE)
    last = (f"MAX({_changed('MAXIFS', Tx.CODE, Tx.QTY_CHANGE)},"
            f"{_changed('MAXIFS', Tx.CODE2, Tx.CHANGE2)})")  # fmt: skip
    before = f'MAP(t,LAMBDA(x,IF(x="",0,IF({last}>MAX({START},{FIRST_CHANGE}),1,0))))'
    # A remainder such as 0.1 + 0.2 - 0.3 leaves is not a holding.
    return (f"IFERROR(LET(t,{code},held,IF(ABS({hc(Hold.QTY)})>0.000000001,1,0),sold,{before},"
            f'keep,(t<>"")*({hc(Hold.CUR)}<>"")*(held+sold)>0,'
            f"SORT(FILTER(t,keep),FILTER(held,keep),FALSE,FILTER({hc(Hold.ROW)},keep),TRUE)),"
            '"")')  # fmt: skip


def _starts() -> str:
    """The day each slot's closes start: a little before the code's first day in the history,
    so that a first trade on a holiday finds one. Apart from the closes, so that these read
    single cells and not the trades, and an edited trade need not ask Google for all again."""
    col = layout.CLOSE_CODES.first_col
    slots = f"${col}${FIRST}:${col}${FIRST + layout.CLOSE_SLOTS - 1}"
    start = f"MAX({START},{FIRST_CHANGE})-{layout.PAST_RATE_LEAD}"
    return f'MAP({slots},LAMBDA(x,IF(x="","",{start})))'


def at_cost_line() -> str:
    """The warning naming the codes past the slots that the history counts at cost on a day
    (`reference_daily.Daily.without_slot`), the first few and how many more; "" when there are
    none. Such a code is held at the end of the history's first day, or of a later day its shares
    changed, before the day `z` from which its typed price counts (tomorrow without one)."""
    past, hc, tc, t = layout.CLOSE_CODES_PAST.ref(), layout.holdings, layout.trades, SHORT
    day, code, code2 = tc(Tx.DAY), tc(Tx.CODE), tc(Tx.CODE2)
    since = f"INDEX({layout.settings(Set.PRICE_DATE)},INDEX({hc(Hold.SET_ROW)},i))"
    changes = ((tc(Tx.QTY_CHANGE), code), (tc(Tx.CHANGE2), code2))
    held = "+".join(f'SUMIFS({change},{of},x,{day},"<"&(INT(e)+1))' for change, of in changes)
    at_cost = (f"LET(i,MATCH(x,{hc(Hold.CODE)},0),s,{layout.HISTORY_START.ref()},"
               f"w,IF(ISNUMBER(INDEX({hc(Hold.MANUAL)},i)),IFERROR(N({since}),0),0),"
               f"z,IF(w>0,MIN(w,TODAY()+1),TODAY()+1),"
               f"d,VSTACK(s,IFERROR(FILTER({day},(({code}=x)+({code2}=x))*ISNUMBER({day})"
               f"*({day}>s)>0),s)),"
               f"MAX(MAP(d,LAMBDA(e,IF(e<z,IF(ABS({held})>0.000000001,1,0),0)))))")  # fmt: skip
    more = f'IF(n>{NAMED},"{t["more"]}"&(n-{NAMED})&"{t["more_end"]}","")'
    return (f'IF(COUNTIF({past},"?*")=0,"",LET(c,FILTER({past},{past}<>""),'
            f'k,MAP(c,LAMBDA(x,{at_cost})),n,SUM(k),IF(n=0,"","{t["at_cost"]}"&'
            f'TEXTJOIN(", ",TRUE,CHOOSEROWS(FILTER(c,k=1),SEQUENCE(MIN({NAMED},n))))&{more}&'
            f'"{t["at_cost_end"]}")))')  # fmt: skip


def _closes(code: str, start: str, count: str) -> str:
    """The closes of the code in cell `code` from the day in `start`, over the cell `count`."""
    return f'LET(c,{code},s,{start},IF(c="","",{history("c", f"/{count}")}))'


def build(ctx: Build) -> None:
    ws, t, area = ctx[Sheet.PAST_CLOSES], PAST_CLOSES, layout.PAST_CLOSES
    paint(ws, FIRST, area.cols + 2)
    title(ws, t["title"], t["sub"])
    first = layout.FIRST_DAY.ref()
    back = f"EDATE(TODAY(),-{12 * layout.HISTORY_YEARS})"
    put(ws, layout.HISTORY_START.a1, f'=IF(N({first})=0,"",MAX({first},{back}))', "yyyy-mm-dd",
        kind="help", bold=True)  # fmt: skip
    codes, starts = layout.CLOSE_CODES.first_col, layout.CLOSE_STARTS
    heads(ws, {codes: t["h_code"], starts: t["h_start"]})
    put_arr(ws, f"{codes}{FIRST}", _codes())
    put_arr(ws, f"{starts}{FIRST}", _starts(), "yyyy-mm-dd")
    column_format(ws, starts, "yyyy-mm-dd")
    row = layout.HISTORY_START.row
    for slot in range(1, layout.CLOSE_SLOTS + 1):
        day, close = layout.past_close_cols(slot)
        code, count = f"${day}${row}", f"${close}${row}"
        listed = FIRST + slot - 1
        put(ws, f"{day}{row}", f'=${codes}${listed}&""', kind="help", bold=True)
        # By what Google says the code's currency is, as today's price is (#93).
        unit = f'IFERROR(GOOGLEFINANCE({code},"currency"),"")'
        put(ws, f"{close}{row}", f'=IF({code}="","",LET(u,{unit},{minor_count("u")}))', "0",
            kind="help")  # fmt: skip
        heads(ws, {day: t["h_day"], close: t["h_close"]})
        closes = _closes(code, f"${starts}${listed}", count)
        put_arr(ws, f"{day}{FIRST}", closes, "yyyy-mm-dd")
        column_format(ws, day, "yyyy-mm-dd")
        put(ws, f"{close}{FIRST}", None, F_LOCAL, kind="help")
    # Makes the rows a full history fills, as on the past-rates sheet.
    put(ws, f"A{area.last_row + 1}", t["end"], kind="help")
