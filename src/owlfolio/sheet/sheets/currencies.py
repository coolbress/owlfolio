"""The hidden currency calculation sheet ("통화 계산"): one row per currency, the base first.

Each currency's stocks and cash, valued in the base currency; the foreign currency
held with the largest value (L3); the exchange summary; and the rate into the base
per currency (Google's, Google's through the dollar, the app's saved one, then the latest
exchange's; the base's own is 1).
Only the currencies that appear in the trades are listed.
"""

from __future__ import annotations

from openpyxl.worksheet.worksheet import Worksheet

from ...money import BRIDGE
from ...trades import Kind
from .. import layout, short
from ..context import Build
from ..labels import CURRENCY_CALC, CURRENCY_CALC_HEADS, DASHBOARD, SHORT, Sheet
from ..layout import Cur, Hold, Tx
from ..refs import down
from ..style import ALERT, F_FX, F_KRW, F_LOCAL, F_PCT, heads, note, paint, put, put_arr, title

tc, hc = layout.trades, layout.holdings
FIRST = layout.CURRENCY_FIRST_ROW


def u(col: str) -> str:
    """One of this sheet's columns, from the first currency row on."""
    return down(col, FIRST)


def uncounted(on: str = "", *, named: bool = False) -> str:
    """The line naming the codes listed past the last rate slot (#259), "" when there are
    none: they have no rate, so they count as 0. `on` is this sheet's prefix when read from
    another sheet. With `named`, the first `short.NAMED` codes, then how many more, so the
    dashboard's one-row line holds it whole (#365); this sheet's own note names every one."""
    past = down(Cur.CODE, layout.CURRENCY_LAST_ROW + 1, on)
    words, end = DASHBOARD["uncounted"], DASHBOARD["uncounted_end"]
    if not named:
        return (f'IFERROR("{words}"&TEXTJOIN(", ",TRUE,FILTER({past},{past}<>""))'
                f'&"{end}","")')  # fmt: skip
    k, more, more_end = short.NAMED, SHORT["more"], SHORT["more_end"]
    return (f'IFERROR(LET(c,FILTER({past},{past}<>""),n,ROWS(c),"{words}"'
            f'&TEXTJOIN(", ",TRUE,CHOOSEROWS(c,SEQUENCE(MIN({k},n))))'
            f'&IF(n>{k},"{more}"&(n-{k})&"{more_end}","")&"{end}"),"")')  # fmt: skip


def nth(col: str, k: int, on: str) -> str:
    """`col` of the currency ranked `k` (#258), "" when fewer are listed. `on` is this
    sheet's prefix: the views read the rows through the rank, never by position."""
    return f'IFERROR(INDEX({down(col, FIRST, on)},MATCH({k},{down(Cur.RANK, FIRST, on)},0)),"")'


def _rank() -> str:
    """The base 1, whatever its value; a foreign currency 2 plus the foreign ones worth more
    in the base and those worth the same listed above it (#258)."""
    code, krw, base = u(Cur.CODE), u(Cur.KRW), layout.BASE.ref()
    foreign = f'({code}<>{base})*({code}<>"")'
    before = f"SUMPRODUCT({foreign}*(({krw}>x)+({krw}=x)*(ROW({code})<r)))"
    return f'MAP({code},{krw},ROW({code}),LAMBDA(k,x,r,IF(k="",,IF(k={base},1,2+{before}))))'


def _each(body: str) -> str:
    return f'IF({u(Cur.CODE)}="",,{body})'


def _abs(cell: layout.Cell) -> str:
    return f"${cell.col}${cell.row}"


def _by_currency(what: str, kind: Kind, sign: str = "") -> str:
    """Per currency, the sum of a trades column over one exchange type."""
    rows = f'SUMIFS({tc(what)},{tc(Tx.KIND)},"{kind.value}",{tc(Tx.CUR)},k)'
    return f'MAP({u(Cur.CODE)},LAMBDA(k,IF(k="",,{sign}{rows})))'


def _at(col: str) -> str:
    """`col` of the trade row whose order key is `o` (see `_last_exchange`)."""
    return f"XLOOKUP(o,{tc(Tx.ORDER)},{tc(col)})"


def _last_exchange(a: str, of: str) -> str:
    """`of`, written with `_at`, on the latest-dated Buy or Sell currency row of currency
    `a` with an amount above 0, on a tie the one counted last in the cash order (the larger
    cash key, #47 piece 11a); "" when there is none."""
    # Only one with an amount: a rate of 0 would be no rate at all.
    latest = [f'MAXIFS({tc(Tx.ORDER)},{tc(Tx.CUR)},{a},{tc(Tx.KIND)},"{kind.value}",'
              f'{tc(Tx.AMOUNT)},">0")'
              for kind in (Kind.FX_BUY, Kind.FX_SELL)]  # fmt: skip
    return f'LET(o,MAX({",".join(latest)}),IF(o=0,"",{of}))'


def _rates(ws: Worksheet) -> None:
    """Today's rate per currency slot (#47): Google's, Google's through the dollar, the app's
    saved one, then the latest exchange's own, whose date is kept beside it so the views can
    name it; 0 when there is none, which the dashboard warns of. GOOGLEFINANCE cannot be an
    array formula, so each slot gets its own cells."""
    base = layout.BASE.ref()
    live, saved, saved_code = layout.CURRENCY_LIVE, Cur.SAVED, Cur.SAVED_CODE
    for r in range(FIRST, FIRST + layout.CURRENCY_SLOTS):
        a = f"${Cur.CODE}{r}"

        def gf(pair: str) -> str:
            return f'GOOGLEFINANCE("CURRENCY:"&{pair})'

        put(ws, f"{live}{r}", f'=IF(OR({a}="",{a}={base}),"",IFERROR({gf(f"{a}&{base}")},""))',
            F_FX, kind="help")  # fmt: skip
        bridge = f'"{BRIDGE}"'
        via = f"{gf(f'{a}&{bridge}')}*{gf(f'{bridge}&{base}')}"
        put(ws, f"{Cur.VIA_USD}{r}", f'=IF(OR({a}="",{a}={base},{a}={bridge},{base}={bridge}),"",'
                                     f'IFERROR({via},""))', F_FX, kind="help")  # fmt: skip
        # From the typed amount and quantity: the rate column reads today's rate, so reading
        # it would make the rate read itself.
        own = _last_exchange(a, f"{_at(Tx.AMOUNT)}/{_at(Tx.QTY)}")
        put(ws, f"{Cur.TRADE_RATE}{r}", f'=IF(OR({a}="",{a}={base}),"",IFERROR({own},""))',
            F_FX, kind="help")  # fmt: skip
        found = [f"ISNUMBER(${live}{r})", f"ISNUMBER(${Cur.VIA_USD}{r})",
                 f"AND(${saved_code}{r}={a},ISNUMBER(${saved}{r}))"]  # fmt: skip
        values = [f"${live}{r}", f"${Cur.VIA_USD}{r}", f"${saved}{r}"]
        rate = f"IF(ISNUMBER(${Cur.TRADE_RATE}{r}),${Cur.TRADE_RATE}{r},0)"
        for test, value in reversed(list(zip(found, values, strict=True))):
            rate = f"IF({test},{value},{rate})"
        put(ws, f"{Cur.RATE}{r}", f'=IF({a}="","",IF({a}={base},1,{rate}))', F_FX, kind="help")
        # The date of the exchange whose rate is used, only when it is.
        used = f'OR({a}="",{a}={base},{",".join(found)},NOT(ISNUMBER(${Cur.TRADE_RATE}{r})))'
        day = _last_exchange(a, _at(Tx.DAY))
        put(ws, f"{Cur.TRADE_DAY}{r}", f'=IF({used},"",IFERROR({day},""))', "yyyy-mm-dd",
            kind="help")  # fmt: skip
        # The saved rate's day, written by the app beside the rate; empty in every build.
        sday = f"${Cur.SAVED_DAY}{r}"
        put(ws, f"{Cur.SAVED_DAY}{r}", None, "yyyy-mm-dd", kind="help")
        # Named by the dashboard only when the saved rate is the rate used (#130): no rate from
        # Google, by its pair or through the dollar, and a saved one for this very code. A day
        # that is not a number above 0 (text, empty, 0) is an unknown day.
        in_use = f'{a}<>"",{a}<>{base},NOT({found[0]}),NOT({found[1]}),{found[2]}'
        dated = f"AND(ISNUMBER({sday}),N({sday})>0)"
        put(ws, f"{Cur.SAVED_USED_DAY}{r}", f'=IF(AND({in_use},{dated}),{sday},"")', "yyyy-mm-dd",
            kind="help")  # fmt: skip
        put(ws, f"{Cur.SAVED_USED_UNKNOWN}{r}", f'=IF(AND({in_use},NOT({dated})),1,"")',
            kind="help")  # fmt: skip


def build(ctx: Build) -> None:
    ws = ctx[Sheet.CURRENCIES]
    paint(ws, 8, 32)  # through AF, the last column (#258)
    title(ws, CURRENCY_CALC["title"], CURRENCY_CALC["sub"])
    note(ws, layout.UNCOUNTED_CURRENCIES.a1, f"={uncounted()}", ALERT)
    code, cash, rate, krw = u(Cur.CODE), u(Cur.CASH), u(Cur.RATE), u(Cur.KRW)
    track, total = layout.TRACK_CASH.ref(), _abs(layout.TOTAL_KRW)
    lc, base = tc(Tx.CUR), layout.BASE.ref()
    # A currency only ever received by an exchange between two foreign currencies (#49)
    # is listed too: it is in CUR2, never in CUR.
    got = tc(Tx.CUR2)
    put(
        ws,
        f"{Cur.CODE}{FIRST}",
        f'=UNIQUE(VSTACK({base},IFERROR(FILTER({lc},{lc}<>"",{lc}<>{base}),{base}),'
        f'IFERROR(FILTER({got},{got}<>""),{base})))',
        kind="help",
    )
    columns = [
        (Cur.STOCK, _each(f"SUMIF({hc(Hold.CUR)},{code},{hc(Hold.VALUE)})"), F_LOCAL),
        # A buy's shortfall (#47) comes into its currency and leaves the base (KRW_FX); an
        # exchange between two foreign currencies brings its amount into CUR2 (#49).
        (Cur.CASH, _each(f'IF({track}="{layout.TRACKED}",SUMIF({lc},{code},{tc(Tx.CASH)})'
                         f"+SUMIF({lc},{code},{tc(Tx.FX_SHORT)})"
                         f"+SUMIF({got},{code},{tc(Tx.CASH2)})"
                         f'+IF({code}={base},SUM({tc(Tx.KRW_FX)}),0),0)'), F_LOCAL),
        (Cur.SUM, _each(f"{u(Cur.STOCK)}+{cash}"), F_LOCAL),
        (Cur.KRW, _each(f"{u(Cur.SUM)}*{rate}"), F_KRW),
        (Cur.SHARE, _each(f"IF({total}=0,0,{krw}/{total})"), F_PCT),
        (Cur.FX_OPEN, _each(f'IF(({code}={base})+({track}<>"{layout.TRACKED}")>0,0,'
                            f'{cash}*{rate}-SUMIF({lc},{code},{tc(Tx.FX_COST_CHANGE)})'
                            f"-SUMIF({got},{code},{tc(Tx.FX2_ADD)}))"), F_KRW),
        (Cur.BOUGHT, _by_currency(Tx.QTY, Kind.FX_BUY), F_LOCAL),
        (Cur.SPENT, _by_currency(Tx.KRW_FX, Kind.FX_BUY, "-"), F_KRW),
        (Cur.AVG_BUY, _each(f"IF({u(Cur.BOUGHT)}=0,0,{u(Cur.SPENT)}/{u(Cur.BOUGHT)})"), F_FX),
        (Cur.SOLD, _by_currency(Tx.QTY, Kind.FX_SELL), F_LOCAL),
        (Cur.GOT, _by_currency(Tx.KRW_FX, Kind.FX_SELL), F_KRW),
        (Cur.AVG_SELL, _each(f"IF({u(Cur.SOLD)}=0,0,{u(Cur.GOT)}/{u(Cur.SOLD)})"), F_FX),
        (Cur.FX_GAIN, _each(f"SUMIF({lc},{code},{tc(Tx.FX_GAIN)})"), F_KRW),
        (Cur.NOW, _each(rate), F_FX),
        (Cur.VS_BUY, _each(f"IF(({u(Cur.AVG_BUY)}=0)+({rate}=0)>0,0,{rate}/{u(Cur.AVG_BUY)}-1)"),
         F_PCT),
    ]  # fmt: skip
    for col, body, fmt in columns:
        put_arr(ws, f"{col}{FIRST}", body, fmt)
    put_arr(ws, f"{Cur.RANK}{FIRST}", _rank(), "0")

    _rates(ws)

    put(ws, "E3", CURRENCY_CALC["total"], kind="help", bold=True)
    for cell, col in ((layout.TOTAL_KRW, Cur.KRW), (layout.FX_GAIN_OPEN, Cur.FX_OPEN)):
        put(ws, cell.a1, f"=SUM({u(col)})", F_KRW, kind="help", bold=True)
    # The foreign currency held with the largest value in the base; "" when none is held.
    held = f'{code}<>"",{code}<>{base},{krw}>0'
    top = f'=IFERROR(INDEX(SORT(FILTER({code},{held}),FILTER({krw},{held}),FALSE),1),"")'
    put(ws, f"K{layout.TOP_FOREIGN.row}", CURRENCY_CALC["top_foreign"], kind="help", bold=True)
    put(ws, layout.TOP_FOREIGN.a1, top, kind="help")
    # The one picked on the dashboard when it is still held (a match by code, so the case the
    # list wrote is kept); Auto, an empty cell and a currency sold out give the largest (#48).
    pick = f"TRIM({layout.CURRENCY_CHOICE.ref()})"
    chosen = (f"=IFERROR(INDEX(FILTER({code},{held}),MATCH({pick},FILTER({code},{held}),0)),"
              f"{layout.TOP_FOREIGN.ref()})")  # fmt: skip
    put(
        ws, f"K{layout.CHOSEN_FOREIGN.row}", CURRENCY_CALC["chosen_foreign"], kind="help", bold=True
    )
    put(ws, layout.CHOSEN_FOREIGN.a1, chosen, kind="help")
    # What the dashboard's "view in another currency" divides the total by (#48): the rate this
    # sheet already uses when the pick is held, else Google's today, so that any currency of the
    # list can be picked. Nothing for the placeholder (not a code, no rate), the base or a rate
    # that could not be had; the label then adds nothing.
    seen = layout.VIEW_RATE
    put(ws, f"N{seen.row}", CURRENCY_CALC["view_rate"], kind="help", bold=True)
    held_rate = f"IFERROR(INDEX({rate},MATCH(c,{code},0)),0)"
    live = f'IFERROR(GOOGLEFINANCE("CURRENCY:"&c&{base}),"")'
    shown = f"TRIM({layout.VIEW_CURRENCY.ref()})"
    put(ws, seen.a1, f'=LET(c,{shown},h,{held_rate},IF(OR(c="",c={base}),"",IF(N(h)>0,h,{live})))',
        F_FX, kind="help")  # fmt: skip
    put(ws, layout.KRW_ASSETS.a1, f"=MAX(SUMIFS({krw},{code},{base}),0)", F_KRW, kind="help")
    put(
        ws,
        layout.FOREIGN_ASSETS.a1,
        f"=MAX({total}-{_abs(layout.KRW_ASSETS)},0)",
        F_KRW,
        kind="help",
    )
    heads(ws, CURRENCY_CALC_HEADS)
