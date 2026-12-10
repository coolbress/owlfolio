"""The hidden holdings calculation sheet ("보유 계산"): one row per code.

Codes appear in the order of their earliest trade in the holdings order (#47 piece 11a),
not their topmost row. Each row sums its
trades into quantity, cost and realised gain, prices the holding (manual
price, then Google Finance, then the record script's saved price) and ranks
it. Google Finance cannot run inside an array formula, so its cells are laid
out once per ticker slot.
"""

from __future__ import annotations

from ...money import GUESSES, MINOR_UNITS
from ...trades import Kind
from .. import layout
from ..context import Build
from ..labels import HOLDINGS_CALC, HOLDINGS_CALC_HEADS, AssetClass, Sheet, class_name
from ..layout import Cur, Hold, Set, Tx
from ..refs import down, normal_code
from ..style import F_FX, F_KRW, F_LOCAL, F_PCT, F_PRICE, heads, paint, put, put_arr, title

tc = layout.trades
FIRST = layout.HOLDING_FIRST_ROW
#: Words in a fund's name; a name containing one is classed as an ETF.
ETF_WORDS = (
    "ETF|ETN|TRUST|FUND|KODEX|TIGER|RISE|ARIRANG|HANARO|KBSTAR|KOSEF|ISHARES|VANGUARD|SPDR|"
    "INVESCO|PROSHARES"
)


def _major(unit: str) -> str:
    """Google's currency `unit` as a currency of the template: a minor unit becomes the
    currency it is a part of, matched exactly, case included (#93); any other stays."""
    text = unit
    for minor, major, _ in reversed(MINOR_UNITS):
        text = f'IF(EXACT({unit},"{minor}"),"{major}",{text})'
    return text


def _count(unit: str) -> str:
    """How many of Google's currency `unit` make one of its major currency: 100 for a minor
    unit, else 1."""
    text = "1"
    for minor, _, count in reversed(MINOR_UNITS):
        text = f'IF(EXACT({unit},"{minor}"),{count},{text})'
    return text


def h(col: str) -> str:
    """One of this sheet's columns, from the first holding row on."""
    return down(col, FIRST)


def _each(body: str) -> str:
    return f'IF({h(Hold.CODE)}="",,{body})'


def _order(v: str) -> str:
    """Rank by `v`, largest first; equal values keep row order."""
    row = h(Hold.ROW)
    return f'COUNTIF({v},">"&{v})+1+MAP({v},{row},LAMBDA(x,r,COUNTIFS({v},x,{row},"<"&r)))'


def _sum_trades(col: str) -> str:
    return f"SUMIF({tc(Tx.CODE)},{h(Hold.CODE)},{tc(col)})"


def _setting(col: str) -> str:
    """What the code's row of the ticker settings table holds in `col`, or empty."""
    value = f"INDEX({layout.settings(col)},i)"
    return f'MAP({h(Hold.SET_ROW)},LAMBDA(i,IF(i="","",IF({value}="","",{value}))))'


def _settings() -> list[tuple[str, str, str | None]]:
    """Each code's row in the ticker settings table, matched by code, and what is set there."""
    keys = normal_code(layout.settings(Set.CODE))
    row = f'MAP({h(Hold.CODE)},LAMBDA(t,IF(t="",,IFERROR(MATCH(t,{keys},0),""))))'
    return [
        (Hold.SET_ROW, row, "0"),
        (Hold.NAME_SET, _setting(Set.NAME), None),
        (Hold.CLASS_SET, _setting(Set.CLASS), None),
        (Hold.MANUAL, _setting(Set.MANUAL), F_PRICE),
        (Hold.TARGET, _setting(Set.TARGET), "0.0%"),
    ]


def _columns() -> list[tuple[str, str, str | None]]:
    a, e, f, q, i = h(Hold.CODE), h(Hold.MANUAL), h(Hold.QTY), h(Hold.VALUE_KRW), h(Hold.CHANGE)
    k, cost_krw, value, price = h(Hold.COST), h(Hold.COST_KRW), h(Hold.VALUE), h(Hold.PRICE)
    live, saved, saved_code = h(Hold.LIVE), h(Hold.SAVED), h(Hold.SAVED_CODE)
    low, high, cur = h(Hold.LOW52), h(Hold.HIGH52), h(Hold.CUR)
    classes = (AssetClass.HOME_STOCKS, AssetClass.FOREIGN_STOCKS, AssetClass.ETF)
    domestic, foreign, etf = map(class_name, classes)
    rates = layout.column(Sheet.CURRENCIES, Cur.CODE, layout.CURRENCY_FIRST_ROW, Cur.RATE)
    rate_at = layout.nth(Cur.CODE, Cur.RATE)
    row, pl = h(Hold.ROW), h(Hold.PL_KRW)
    dividend = Kind.DIVIDEND.value
    # Written, else Google's, else a near-certain guess (#38); else the old stock's, if the
    # code came from a corporate action (#75); else none: left out. The old stock's is read
    # from the first three, so it is one step and nothing refers to itself.
    guessed = '""'
    for pattern, code in reversed(GUESSES):
        guessed = f'IF(REGEXMATCH({a},"{pattern}"),"{code}",{guessed})'
    own, new, gave = h(Hold.CUR_OWN), tc(Tx.CODE), tc(Tx.CODE2)
    old = f'CHOOSEROWS(FILTER({gave},{new}=t,{gave}<>""),-1)'
    return [
        (Hold.ROW, f"ROW({a})", "0"),
        (Hold.NAME, _each(f'IF({h(Hold.NAME_SET)}<>"",{h(Hold.NAME_SET)},'
                          f'IF({h(Hold.GF_NAME)}<>"",{h(Hold.GF_NAME)},{a}))'), None),
        (Hold.CUR_OWN, _each(f'IF({h(Hold.CUR_SET)}<>"",{h(Hold.CUR_SET)},'
                             f'IF({h(Hold.GF_CUR)}<>"",{_major(h(Hold.GF_CUR))},{guessed}))'),
         None),
        (Hold.CUR, f'MAP({a},{own},LAMBDA(t,o,IF(t="",,IF(o<>"",o,'
                   f'IFERROR(INDEX({own},MATCH({old},{a},0)),"")))))', None),
        (Hold.CLASS, _each(f'IF({h(Hold.CLASS_SET)}<>"",{h(Hold.CLASS_SET)},'
                           f'IF(REGEXMATCH(UPPER({h(Hold.NAME)}),"{ETF_WORDS}"),"{etf}",'
                           f'IF({cur}={layout.BASE.ref()},"{domestic}","{foreign}")))'),
         None),
        # With what corporate actions took from the code as the old one (#75).
        (Hold.QTY, _each(f"{_sum_trades(Tx.QTY_CHANGE)}+SUMIF({tc(Tx.CODE2)},{a},"
                         f"{tc(Tx.CHANGE2)})"), None),
        (Hold.COST, _each(f"ROUND({_sum_trades(Tx.COST_CHANGE)}+SUMIF({tc(Tx.CODE2)},{a},"
                          f"{tc(Tx.COST2_CHANGE)}),6)"), F_LOCAL),
        (Hold.COST_KRW, _each(f"ROUND({_sum_trades(Tx.COST_KRW_CHANGE)}+SUMIF({tc(Tx.CODE2)},{a},"
                              f"{tc(Tx.COST2_KRW_CHANGE)}),4)"), F_KRW),
        # A price, so below 1 it shows its digits as a typed price does (#96, #47 piece 14).
        (Hold.AVG, _each(f"IF({f}=0,0,{k}/{f})"), F_PRICE),
        (Hold.PRICE, _each(f'IF({e}<>"",{e},IF(ISNUMBER({live}),{live},'
                           f"IF(({saved_code}={a})*ISNUMBER({saved})>0,{saved},0)))"), F_PRICE),
        (Hold.POS52, _each(f"IF(ISNUMBER({low})*ISNUMBER({high})*ISNUMBER({live})>0,"
                           f'IFERROR(({price}-{low})/({high}-{low}),""),"")'), "0%"),
        (Hold.VALUE, _each(f"{f}*{price}"), F_LOCAL),
        (Hold.PL, _each(f"{value}-{k}"), F_LOCAL),
        (Hold.RET, _each(f"IF({k}=0,0,({value}-{k})/{k})"), F_PCT),
        (Hold.RATE, _each(f"IFERROR(VLOOKUP({cur},{rates},{rate_at},FALSE),1)"), F_FX),
        (Hold.VALUE_KRW, _each(f"{value}*{h(Hold.RATE)}"), F_KRW),
        (Hold.PL_KRW, _each(f"{q}-{cost_krw}"), F_KRW),
        (Hold.RET_KRW, _each(f"IF({cost_krw}=0,0,({q}-{cost_krw})/{cost_krw})"), F_PCT),
        (Hold.WEIGHT, _each(f"IF(SUM({q})=0,0,{q}/SUM({q}))"), F_PCT),
        (Hold.TODAY_KRW, _each(f"IF(ISNUMBER({i}),{q}*{i}/(1+{i}),0)"), F_KRW),
        (Hold.REALIZED, _each(_sum_trades(Tx.REALIZED_KRW)), F_KRW),
        (Hold.DIV, _each(_sum_trades(Tx.INCOME_KRW)), F_KRW),
        (Hold.TOTAL_PL, _each(f"{pl}+{h(Hold.REALIZED)}+{h(Hold.DIV)}"), F_KRW),
        (Hold.USING_SAVED, f'IF({a}="",0,IF(({e}="")*(1-ISNUMBER({live}))*({saved_code}={a})'
                           f"*ISNUMBER({saved})>0,1,0))", "0"),
        (Hold.DIV12, f'MAP({a},LAMBDA(k,IF(k="",,SUMIFS({tc(Tx.INCOME_KRW)},{tc(Tx.CODE)},k,'
                     f'{tc(Tx.KIND)},"{dividend}",{tc(Tx.DAY)},">="&EDATE(TODAY(),-12)))))', F_KRW),
        (Hold.VALUE_RANK, f'IF({a}="",0,IF({q}>0,{_order(q)},0))', "0"),
        (Hold.DIV_RANK, f'IF({a}="",0,IF({h(Hold.DIV)}>0,{_order(h(Hold.DIV))},0))', "0"),
        (Hold.PL_RANK, f'IF({a}="",0,{_order(h(Hold.TOTAL_PL))})', "0"),
        (Hold.HELD_ORDER, f'IF({a}="",0,IF({f}>0,MAP({q},{row},LAMBDA(q,r,COUNTIFS({f},">0",'
                          f'{q},">"&q)+COUNTIFS({f},">0",{q},q,{row},"<"&r)+1)),0))', "0"),
        # 1 on a code held now, of known currency, whose price is 0: no typed price, no
        # quote, no saved price. The settings sheet's note has the same condition and also
        # shows on a sold-out code; a row valued at a typed price is told by column E, not by
        # this (#155, decided 2026-12-10).
        (Hold.NO_QUOTE, _each(f'IF(({f}>0)*({cur}<>"")*({price}=0)>0,1,"")'), "0"),
        # A code whose currency is unknown is named above the tables, not listed as closed.
        (Hold.CLOSED_ORDER, f'IF({a}="",,IF(({f}=0)*({cur}<>""),MAP({row},LAMBDA(r,'
                            f'COUNTIFS({a},"<>",{f},0,{cur},"<>",{row},"<="&r))),))', "0"),
        *_rebalance(),
    ]  # fmt: skip


def _rebalance() -> list[tuple[str, str, str | None]]:
    """What the rebalance sheet reads of every code (#299): its table takes rows by RB_ORDER
    and its totals sum these columns, so a code past the table's rows still counts."""
    a, f, q, w = h(Hold.CODE), h(Hold.QTY), h(Hold.VALUE_KRW), h(Hold.TARGET)
    total, new = layout.TOTAL_KRW.ref(), f"N({layout.CONTRIBUTION.ref()})"
    need = f"{w}*({total}+{new})-{q}"
    keep = f'({a}<>"")*((({f}>0)+({w}<>""))>0)'
    return [
        (Hold.RB_ORDER, f"LET(k,{keep},IF(k,SCAN(0,k,LAMBDA(n,x,n+x)),0))", "0"),
        (Hold.RB_GAP, _each(f'IF({w}="","",IF({total}=0,0,{q}/{total})-{w})'), F_PCT),
        (Hold.RB_NEED, _each(f'IF({w}="",0,IF({need}>0,{need},0))'), F_KRW),
        (Hold.RB_DIST, _each(f'IF({w}="",0,ABS({h(Hold.RB_GAP)}))'), "0.000"),
    ]


def _quotes(r: int) -> list[tuple[str, str, str | None]]:
    """The Google Finance cells of one ticker slot."""
    a, quote = f"${Hold.CODE}{r}", f"${Hold.QUOTE}{r}"
    off = f'OR({a}="",${Hold.MANUAL}{r}<>"")'

    def gf(attr: str, per: str = "") -> str:
        return f'IFERROR(GOOGLEFINANCE({quote},"{attr}"){per},"")'

    # A price in a minor unit is divided into the major currency's (#93), by what Google
    # says the code's currency is, whatever currency the row writes.
    part = f"/{_count(f'${Hold.GF_CUR}{r}')}"
    return [
        (Hold.QUOTE, f'=IF({a}="","",{a})', None),
        (Hold.LIVE, f'=IF({off},"",{gf("price", part)})', F_LOCAL),
        (Hold.CHANGE, f'=IF({off},"",IFERROR(GOOGLEFINANCE({quote},"changepct")/100,""))', F_PCT),
        (Hold.LOW52, f'=IF({off},"",{gf("low52", part)})', F_LOCAL),
        (Hold.HIGH52, f'=IF({off},"",{gf("high52", part)})', F_LOCAL),
        (Hold.GF_NAME, f'=IF({a}="","",{gf("name")})', None),
        (Hold.GF_CUR, f'=IF({a}="","",{gf("currency")})', None),
    ]


def build(ctx: Build) -> None:
    ws = ctx[Sheet.HOLDINGS]
    paint(ws, 8, 60)
    title(ws, HOLDINGS_CALC["title"], HOLDINGS_CALC["sub"])
    a, d, when = h(Hold.CODE), tc(Tx.CODE), tc(Tx.HOLD_ORDER)
    # Each code at its earliest trade in the holdings order, not its topmost row (decided
    # 2026-12-04, 3; #47 piece 11a): the rebalance table, the sold-out list, the ranks'
    # tie-break and the settings sheet's codes found all follow this list.
    put(ws, f"{Hold.CODE}{FIRST}",
        f'=IFERROR(UNIQUE(SORT(FILTER({d},{d}<>""),FILTER({when},{d}<>""),TRUE)),)',
        kind="help")  # fmt: skip
    # The latest currency written on the code's trade rows.
    cur_in = tc(Tx.CUR_IN)
    latest = f'CHOOSEROWS(FILTER({cur_in},{d}=t,{cur_in}<>""),-1)'
    put(ws, f"{Hold.CUR_SET}{FIRST}", f'=MAP({a},LAMBDA(t,IF(t="",,IFERROR({latest},""))))',
        kind="help")  # fmt: skip
    for col, body, fmt in _settings() + _columns():
        put_arr(ws, f"{col}{FIRST}", body, fmt)
    for r in range(FIRST, layout.HOLDING_LAST_ROW + 1):
        for col, formula, fmt in _quotes(r):
            put(ws, f"{col}{r}", formula, fmt, kind="help")
        ws[f"{Hold.SAVED_CODE}{r}"].number_format = "@"  # the script writes codes as text
    heads(ws, HOLDINGS_CALC_HEADS)
