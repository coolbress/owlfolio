"""The hidden past-rates sheet ("지난 환율"): each foreign currency's daily rates into the base.

One table for everything that needs a past day's rate (#50): two columns per slot of the
currency sheet, the day and the rate, oldest first, from a little before the first trade to
today. A day with no rate of its own has no row; its reader takes the last row before it.
"""

from __future__ import annotations

from ...money import BRIDGE
from .. import layout
from ..context import Build
from ..labels import PAST_RATES, Sheet
from ..layout import Cur
from ..style import F_FX, column_format, heads, paint, put, put_arr, title

FIRST = layout.PAST_RATES.first_row


def history(quote: str, per: str = "") -> str:
    """Google's daily closes of `quote` from day `s` to today as two columns, the whole day and
    the close (with `per` after it, a division), without Google's heading row; "" when it has
    none. The day Google gives carries a time of day, which INT drops."""
    g = f'GOOGLEFINANCE({quote},"price",s,TODAY())'
    return (f"IFERROR(LET(g,{g},FILTER(HSTACK(INT(INDEX(g,,1)),INDEX(g,,2){per}),"
            f'ISNUMBER(INDEX(g,,2)))),"")')  # fmt: skip


def _history(pair: str) -> str:
    return history(f'"CURRENCY:"&{pair}')


def _rates(code: str) -> str:
    """The table of the currency in cell `code`: its own pair with the base, and through the
    dollar only when that pair has no rate at all, as today's rate does (#47). Through the
    dollar, a day takes the dollar's last rate on or before it."""
    base, bridge = layout.BASE.ref(), f'"{BRIDGE}"'
    day = layout.FIRST_DAY.ref()
    start = f"MAX(d-{layout.PAST_RATE_LEAD},TODAY()-{layout.PAST_RATES.rows - 1})"
    crossed = 'MAP(INDEX(x,,1),INDEX(x,,2),LAMBDA(a,b,IFERROR(b*VLOOKUP(a,y,2,TRUE),"")))'
    via = (f"LET(x,{_history(f'c&{bridge}')},y,{_history(f'{bridge}&{base}')},"
           f'IFERROR(LET(v,{crossed},FILTER(HSTACK(INDEX(x,,1),v),ISNUMBER(v))),""))')  # fmt: skip
    none = f'IF(OR(c={bridge},{base}={bridge}),"",{via})'
    return (f'LET(c,{code},d,{day},IF(OR(c="",N(d)=0),"",LET(s,{start},'
            f"h,{_history(f'c&{base}')},IF(COUNT(h)>0,h,{none}))))")  # fmt: skip


def build(ctx: Build) -> None:
    ws = ctx[Sheet.PAST_RATES]
    paint(ws, FIRST, layout.PAST_RATES.cols)
    title(ws, PAST_RATES["title"], PAST_RATES["sub"])
    base = layout.BASE.ref()
    for slot in range(1, layout.CURRENCY_SLOTS):
        day, rate = layout.past_rate_cols(slot)
        code = f"{day}{layout.PAST_RATE_CODE_ROW}"
        listed = layout.Cell(Sheet.CURRENCIES, Cur.CODE, layout.CURRENCY_FIRST_ROW + slot).ref()
        # The base is never listed twice; should it be, it has no rate into itself.
        put(ws, code, f'=IF({listed}={base},"",{listed}&"")', kind="help", bold=True)
        heads(ws, {day: PAST_RATES["h_day"], rate: PAST_RATES["h_rate"]})
        put_arr(ws, f"{day}{FIRST}", _rates(f"${day}${layout.PAST_RATE_CODE_ROW}"), "yyyy-mm-dd")
        column_format(ws, day, "yyyy-mm-dd")
        put(ws, f"{rate}{FIRST}", None, F_FX, kind="help")
    # Google Sheets gives an imported sheet the rows its file uses, and a result that runs past
    # the last one is refused whole: this mark, under the last row the rates can fill, makes room.
    put(ws, f"A{layout.PAST_RATES.last_row + 1}", PAST_RATES["end"], kind="help")
