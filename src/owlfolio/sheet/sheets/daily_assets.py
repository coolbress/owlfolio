"""The hidden daily-assets sheet ("날짜별 자산"): total assets on each day of the history (#50).

One row a day on the calendar, oldest first, computed from the trades and never recorded: the
cash and the shares the trades up to the day leave, at the day's rates and closes. The last row
is today, valued in the same way at the quotes and rates of now. The rules are in
docs/builder/calculation-rules.md, "Total assets on past days"; `owlfolio.reference_daily`
computes the same apart from these formulas.

Each currency and each code with closes has columns of its own, so that no formula works
through every code and every day at once.
"""

from __future__ import annotations

from dataclasses import replace

from ...reference import DUST
from ...trades import Kind
from .. import layout
from ..context import Build
from ..labels import DAILY_ASSETS, Sheet
from ..layout import Cur, Hold, Set, Tx
from ..style import F_FX, F_KRW, column_format, heads, paint, put, put_arr, title

tc, hc = layout.trades, layout.holdings
AREA = layout.DAILY_ASSETS
FIRST, LAST = AREA.first_row, AREA.last_row
CODES = layout.DAILY_CODE_ROW
F_RETURN, F_INDEX = "+0.00%;-0.00%;0.00%", "0.0000"
COUNT = f"${layout.DAILY_COUNT.col}${layout.DAILY_COUNT.row}"


def _rows(first: str, last: str | None = None) -> str:
    """This sheet's columns from `first` to `last`, the history's days only."""
    end = last or first
    return f"${first}${FIRST}:INDEX(${end}${FIRST}:${end}${LAST},MAX({COUNT},1))"


DAYS = _rows(AREA.first_col)


def _on_days(body: str, when: str = "") -> str:
    """`body`, with `t` the days; "" without a history or where `when` holds."""
    off = f"OR({COUNT}=0,{when})" if when else f"{COUNT}=0"
    return f'IF({off},"",LET(t,{DAYS},{body}))'


def _rate(code: str, slot: int) -> str:
    """A currency's rate each day: the last past one on or before it, else the currency
    sheet's. On the last day, today, Google's live one comes first."""
    live, via, listed = (layout.Cell(Sheet.CURRENCIES, c, layout.CURRENCY_FIRST_ROW + slot).ref()
                         for c in (layout.CURRENCY_LIVE, Cur.VIA_USD, Cur.RATE))  # fmt: skip
    if slot == 0:
        return _on_days("t*0+1")
    day, rate = layout.past_rate_cols(slot)
    table = replace(layout.PAST_RATES, first_col=day, last_col=rate).ref()
    return _on_days(f"LET(x,IFERROR(VLOOKUP(t,{table},2,TRUE),{listed}),IF(t=MAX(t),"
                    f"IF(N({live})>0,{live},IF(N({via})>0,{via},x)),x))", f'{code}=""')  # fmt: skip


def _cash(code: str, rate: str) -> str:
    """A currency's cash at the end of each day, in the base: as the currency sheet sums it."""
    cur, got, day = tc(Tx.CUR), tc(Tx.CUR2), tc(Tx.DAY)
    until = f'{day},"<"&(x+1)'  # a day typed with a time of day is still that day
    held = (f"SUMIFS({tc(Tx.CASH)},{cur},k,{until})+SUMIFS({tc(Tx.FX_SHORT)},{cur},k,{until})"
            f"+SUMIFS({tc(Tx.CASH2)},{got},k,{until})"
            f"+IF(k={layout.BASE.ref()},SUMIFS({tc(Tx.KRW_FX)},{until}),0)")  # fmt: skip
    return _on_days(f"LET(k,{code},MAP(t,LAMBDA(x,{held})))*{_rows(rate)}",
                    f'{code}="",{layout.TRACK_CASH.ref()}<>"{layout.TRACKED}"')  # fmt: skip


def _of_code(col: str, col2: str) -> str:
    """Two trades columns, each over the rows of code `c`: as the code, then as a corporate
    action's old one. One 0 stands for no rows; on day 0 it adds nothing. What is no number is
    0: MMULT refuses a blank or text, as a half-written split's quantity is."""
    own, old = (f"IFERROR(FILTER({what},{tc(code)}=c),0)"
                for what, code in ((col, Tx.CODE), (col2, Tx.CODE2)))  # fmt: skip
    return f"LET(x,VSTACK({own},{old}),IF(ISNUMBER(x),x,0))"


def _value(result: str, closes: str | None) -> str:
    """`result` for code `c` on the days `t`, from `a`, its worth at the close, and `b`, its
    worth at a typed price or at cost, both in the base; without `closes` there is only `b`.

    Google's closes are adjusted for every split so far, so the shares are too: times, for
    each day with a split after `t`, the shares with it over the shares the day before left."""
    # A day that is text is after every other: the cash, summed by SUMIFS, has no such row.
    day = f"IF(ISNUMBER({tc(Tx.DAY)}),INT({tc(Tx.DAY)}),99999)"
    split = f'IF({tc(Tx.KIND)}="{Kind.SPLIT.value}",{tc(Tx.QTY_CHANGE)},0)'
    at = f"MATCH(c,{hc(Hold.CODE)},0)"
    since = f"INDEX({layout.settings(Set.PRICE_DATE)},INDEX({hc(Hold.SET_ROW)},i))"
    one, end = (layout.daily_currency_cols(n)[0] for n in (0, layout.CURRENCY_SLOTS - 1))
    top, rates = f"${one}${CODES}:${end}${CODES}", _rows(one, end)
    close = 'v,""'
    if closes:  # today the quote of now, when Google gives one and there is a close to follow
        close = (f'x,IFERROR(VLOOKUP(t,{closes},2,TRUE),""),'
                 f"n,IFERROR(N(INDEX({hc(Hold.LIVE)},i)),0),"
                 f'v,IF((t=MAX(t))*(n>0)*(x<>"")>0,n,x)')  # fmt: skip
    return (
        f"LET(i,{at},d,{_of_code(day, day)},"
        f"q,{_of_code(tc(Tx.QTY_CHANGE), tc(Tx.CHANGE2))},"
        f"k,{_of_code(tc(Tx.COST_KRW_CHANGE), tc(Tx.COST2_KRW_CHANGE))},"
        f"w,{_of_code(split, f'0*{tc(Tx.CHANGE2)}')},"
        # What the trades up to each day leave; 0.1 + 0.2 - 0.3 is nothing held.
        f"m,IF(TRANSPOSE(d)<=t,1,0),o,MMULT(m,q),h,IF(ABS(o)>0.000000001,o,0),"
        f"s,VSTACK(0,IFERROR(UNIQUE(FILTER(d,w<>0)),0)),"
        f"p,MMULT(IF(TRANSPOSE(d)<s,1,0),q),g,p+MMULT(IF(TRANSPOSE(d)=s,1,0),w),"
        f"r,IF(ABS(p)>0.000000001,IF(g/p>0,g/p,1),1),"
        f"f,EXP(MMULT(IF(TRANSPOSE(s)>t,1,0),LN(r))),"
        f"u,IFERROR(INDEX({rates},,MATCH(INDEX({hc(Hold.CUR)},i),{top},0)),0),"
        f"y,INDEX({hc(Hold.MANUAL)},i),z,IFERROR({since},0),"
        f"e,IF(ISNUMBER(y),IF(N(z)=0,0,IF(t>=z,1,0)),0),"
        f"{close},"
        f'a,IF(e=1,0,IF(v="",0,h*f*v*u)),'
        f'b,IF(e=1,h*f*y*u,IF(v="",IF(h=0,0,MMULT(m,k)),0)),'
        f"{result})"
    )


def _returns() -> list[tuple[str, str, str]]:
    """Each day's return and the index the days chain into: the columns right of the codes, each
    with its formula and format, in the order of `layout.DAILY_RETURN_COLS`.

    Money put in is there from the start of its day, money taken out until its end (decided
    2026-12-13). A day with nothing to earn on earns 0, and so does one that starts or ends
    below 0, where a row is missing, and the first one when trades came before it: what was
    there at its start is not computed."""
    put_in, taken_out, earned, index, peak, drawdown = layout.DAILY_RETURN_COLS
    total, flow, day = layout.DAILY_COLS[1], tc(Tx.FLOW_OWN), tc(Tx.FLOW_DAY)

    def flows(sign: str, side: str) -> str:
        """Each currency's at the day's rate, as the total has it: at its average cost, money
        taken out after a rise of the currency would read as a loss."""
        parts = []
        for slot in range(layout.CURRENCY_SLOTS):
            rate = layout.daily_currency_cols(slot)[0]
            code = f"${rate}${CODES}"
            of_day = (f'SUMIFS({flow},{tc(Tx.CUR)},{code},{day},">="&x,{day},"<"&(x+1),'
                      f'{flow},"{side}")')  # fmt: skip
            parts.append(f'IF({code}="",0,MAP(t,LAMBDA(x,{of_day}))*{_rows(rate)})')
        return f"{sign}({'+'.join(parts)})"

    # The total of the day before: one row up, so over the first day stands a heading.
    before = f"${total}${FIRST - 1}:INDEX(${total}${FIRST - 1}:${total}${LAST - 1},MAX({COUNT},1))"
    cut = f"(t=MIN(t))*(INT({layout.HISTORY_START.ref()})>INT({layout.FIRST_DAY.ref()}))"
    return [
        (put_in, flows("-", "<0"), F_KRW),
        (taken_out, flows("", ">0"), F_KRW),
        (earned, f"LET(b,{before},p,IF(ISNUMBER(b),b,0),d,p+{_rows(put_in)},e,{_rows(total)},"
                 f"IF((d<{DUST})+(p<-{DUST})+(e<-{DUST})+{cut}>0,0,"
                 f"(e+{_rows(taken_out)})/d-1))", F_RETURN),
        (index, f"SCAN(1,{_rows(earned)},LAMBDA(j,x,j*(1+x)))", F_INDEX),
        (peak, f"SCAN(1,{_rows(index)},LAMBDA(j,x,MAX(j,x)))", F_INDEX),
        (drawdown, f"{_rows(index)}/{_rows(peak)}-1", F_RETURN),
    ]  # fmt: skip


def build(ctx: Build) -> None:
    ws, t = ctx[Sheet.DAILY_ASSETS], DAILY_ASSETS
    paint(ws, FIRST, AREA.cols + len(layout.DAILY_RETURN_COLS))
    title(ws, t["title"], t["sub"])
    start = layout.HISTORY_START.ref()
    put(ws, layout.DAILY_COUNT.a1, f"=IF(N({start})=0,0,MAX(TODAY()-INT({start})+1,0))", "0",
        kind="help", bold=True)  # fmt: skip
    day, total, net_in, by_hand, beyond = layout.DAILY_COLS
    heads(ws, {day: t["h_day"], total: t["h_total"], net_in: t["h_net_in"],
               by_hand: t["h_by_hand"], beyond: t["h_beyond"]})  # fmt: skip
    put_arr(ws, f"{day}{FIRST}", f'IF({COUNT}=0,"",SEQUENCE({COUNT},1,INT({start})))',
            "yyyy-mm-dd")  # fmt: skip
    column_format(ws, day, "yyyy-mm-dd")
    cash, slots = layout.daily_currency_cols(0)[1], layout.daily_code_cols(1)[0]

    def summed(first: str, weight: str) -> str:
        """Each day's sum of the columns from `first` to the last, each times its `weight`."""
        numbers = f"COLUMN(${first}${CODES}:${AREA.last_col}${CODES})"
        return (f'LET(v,{_rows(first, AREA.last_col)},MMULT(IF(v="",0,v),'
                f"TRANSPOSE({weight.format(numbers)})))")  # fmt: skip

    past = f'IF({_rows(beyond)}="",0,{_rows(beyond)})'
    odd = f"MOD({{}}-COLUMN(${slots}${CODES}),2)"  # 1 on a code's second column
    for col, body in (
        (total, f"{past}+{summed(cash, '{}*0+1')}"),
        (net_in, f'-SUMIF({tc(Tx.FLOW_DAY)},"<"&(t+1),{tc(Tx.FLOW)})'),
        (by_hand, f"{past}+{summed(slots, odd)}"),
    ):
        put_arr(ws, f"{col}{FIRST}", _on_days(body), F_KRW)
    codes = layout.CLOSE_CODES
    past_slots = replace(codes, first_row=codes.first_row + layout.CLOSE_SLOTS).ref()
    put_arr(ws, f"{beyond}{FIRST}", _on_days(
        f'REDUCE(t*0,FILTER({past_slots},{past_slots}<>""),LAMBDA(j,c,j+{_value("b", None)}))',
        f'COUNTIF({past_slots},"?*")=0'), F_KRW)  # fmt: skip

    for slot in range(layout.CURRENCY_SLOTS):
        rate, held = layout.daily_currency_cols(slot)
        listed = layout.Cell(Sheet.CURRENCIES, Cur.CODE, layout.CURRENCY_FIRST_ROW + slot).ref()
        code = f"${rate}${CODES}"
        put(ws, f"{rate}{CODES}", f'={listed}&""', kind="help", bold=True)
        put(ws, f"{held}{CODES}", f"={code}", kind="help", bold=True)
        heads(ws, {rate: t["h_rate"], held: t["h_cash"]})
        put_arr(ws, f"{rate}{FIRST}", _rate(code, slot), F_FX)
        put_arr(ws, f"{held}{FIRST}", _cash(code, rate), F_KRW)
    for slot in range(1, layout.CLOSE_SLOTS + 1):
        quoted, hand = layout.daily_code_cols(slot)
        listed = layout.Cell(codes.on, codes.first_col, codes.first_row + slot - 1).ref()
        code = f"${quoted}${CODES}"
        put(ws, f"{quoted}{CODES}", f'={listed}&""', kind="help", bold=True)
        heads(ws, {quoted: t["h_quoted"], hand: t["h_hand"]})
        of, close = layout.past_close_cols(slot)
        closes = replace(layout.PAST_CLOSES, first_col=of, last_col=close).ref()
        value = f"LET(c,{code},{_value('HSTACK(a,b)', closes)})"
        put_arr(ws, f"{quoted}{FIRST}", _on_days(value, f'{code}=""'), F_KRW)
        put(ws, f"{hand}{FIRST}", None, F_KRW, kind="help")
    named = ("h_put_in", "h_taken_out", "h_return", "h_index", "h_peak", "h_drawdown")
    for key, (col, body, fmt) in zip(named, _returns(), strict=True):
        heads(ws, {col: t[key]})
        put_arr(ws, f"{col}{FIRST}", _on_days(body), fmt)
        column_format(ws, col, fmt)
    # Makes the rows a full history fills, as on the past-rates sheet.
    put(ws, f"A{LAST + 1}", t["end"], kind="help")
