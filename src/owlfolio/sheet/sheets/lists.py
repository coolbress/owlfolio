"""The hidden lists sheet ("환율과 목록"): shared lists, chart options, core values.

The core values (`layout.CORE`, B14:B24) are computed here once and read by
the dashboard, the performance sheet and the scripts.
"""

from __future__ import annotations

from collections.abc import Mapping

from openpyxl.utils import column_index_from_string, get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from ... import markets, money
from ...trades import SHEET_KINDS, Kind
from .. import layout
from ..context import Build
from ..labels import (
    DAILY_ASSETS,
    DASHBOARD,
    DIVIDENDS,
    LISTS,
    Sheet,
    currencies,
    kind_name,
    kind_words,
    sheet_name,
)
from ..layout import Hold, Month, Tx
from ..refs import sheet
from ..style import F_KRW, heads, paint, put, title
from . import dashboard

SIGNED_PCT = "+0.0%;-0.0%;0.0%"


tc, hc = layout.trades, layout.holdings


def alias_rows() -> list[tuple[str, Kind]]:
    """The alias table's rows: this language's names in drop-down order, then its old
    names for each type. Another language's words are not here (#36)."""
    names = [(kind_name(kind), kind) for kind in SHEET_KINDS]
    others = [(w, kind) for kind in SHEET_KINDS for w in kind_words(kind) if w != kind_name(kind)]
    rows = names + others
    if len(rows) > layout.KIND_ALIASES.rows:
        msg = f"{len(rows)} type words do not fit the alias table's {layout.KIND_ALIASES.rows} rows"
        raise ValueError(msg)
    return rows


def _here(cell: layout.Cell) -> str:
    """A cell of this sheet, absolute, as the formulas on it write one."""
    return f"${cell.col}${cell.row}"


def _first_close(tick: str) -> str:
    """The index's first close in the week from the first trade day; an error with none."""
    day = _here(layout.FIRST_DAY)
    return f'INDEX(GOOGLEFINANCE({tick},"close",{day},{day}+7),2,2)'


def _bench(tick: str, rate: str | None = None) -> str:
    """The index's change since the first trade day; `tick` is a ticker as formula text
    (a quoted string, or an expression that gives one). With `rate`, a cell holding the
    pair's rate today over its rate then, the change is in the pair's other currency; empty,
    or 0, leaves the index's own."""
    day = _here(layout.FIRST_DAY)
    grown = f"*IF(N({rate})=0,1,{rate})" if rate else ""
    return (
        f'IF({day}="","",IFERROR(GOOGLEFINANCE({tick},"price")/{_first_close(tick)}{grown}-1,""))'
    )


def chosen() -> tuple[str, str]:
    """The name chosen on the dashboard and its ticker, as formula text (#48): an empty cell
    is the default; a name on the list gives its ticker; anything else typed is the ticker."""
    pick = f"TRIM({layout.BENCH_CHOICE.ref()})"
    name = f'IF({pick}="","{markets.DEFAULT_BENCHMARK}",{pick})'
    return name, f"IFERROR(VLOOKUP({name},{layout.BENCHMARKS.ref()},2,FALSE),{name})"


def _chosen_cells(t: Mapping[str, str]) -> list[tuple[layout.Cell, str, str, str]]:
    """The chosen index's change in the base, its name, its currency, the pair's change in
    rate and how the number is shown (#48, piece 3). The currency is the table's, or a
    guess from the exchange for a ticker typed by hand. The change in rate is the pair's
    rate today over its rate on the first day, 1 for the base itself, empty when the pair
    gives either rate or the currency is unknown: the change then stays the index's own, and
    the note names its currency. With a trade and no change, the note says what Google does not
    give: the past close, or else the price now (#408)."""
    name, tick = chosen()
    base, day = layout.BASE.ref(), _here(layout.FIRST_DAY)
    cur, fx = _here(layout.BENCH_CUR), _here(layout.BENCH_FX)
    pair = f'"CURRENCY:"&{cur}&{base}'
    ratio = (f'IF(OR({day}="",{cur}=""),"",IF({cur}={base},1,IFERROR(GOOGLEFINANCE({pair})/'
             f'INDEX(GOOGLEFINANCE({pair},"close",{day},{day}+7),2,2),"")))')  # fmt: skip
    own = f'{t["note_own_pre"]}"&{cur}&"{t["note_own_post"]}'
    shown = f'{t["note_conv_pre"]}"&{base}&"{t["note_conv_post"]}'
    missing = (f'IF({day}="","",IF(IFERROR({_first_close(tick)},0)>0,'
               f'"{t["note_no_price"]}","{t["note_no_close"]}"))')  # fmt: skip
    note = (f'IF({_here(layout.BENCH_CHANGE)}="",{missing},IF({cur}="","{t["note_unknown"]}",'
            f'IF({fx}="","{own}",IF({cur}={base},"","{shown}"))))')  # fmt: skip
    return [
        (layout.BENCH_CHANGE, t["bench"], "=" + _bench(tick, fx), SIGNED_PCT),
        (layout.BENCH_NAME, t["bench_name"], "=" + name, "General"),
        (layout.BENCH_CUR, t["bench_cur"], f"=IFERROR(VLOOKUP({name},{layout.BENCHMARKS.ref()},"
                                           f"3,FALSE),{money.guess_formula(tick)})", "General"),
        (layout.BENCH_FX, t["bench_fx"], "=" + ratio, "0.0000"),
        (layout.BENCH_NOTE, t["bench_note"], "=" + note, "General"),
    ]  # fmt: skip


def _core(t: Mapping[str, str]) -> list[tuple[layout.Cell, str, str, str]]:
    total, days = layout.TOTAL_KRW.ref(), layout.DAILY_COUNT.ref()
    _, _, _, index, _, drawdown = map(layout.history, layout.DAILY_RETURN_COLS)
    # Under a year since the first cash flow, the plain return since then, not
    # annualized (#290): XIRR would multiply a few days' gain up to a year. The gain over
    # all the money put in, not over net deposits, which a withdrawal shrinks toward 0.
    gain = f"{layout.TOTAL.ref()}-{layout.NET_IN.ref()}"
    plain = f'LET(i,-SUMIF({tc(Tx.FLOW)},"<0"),IF(i<=0,"",({gain})/i))'
    xirr = f"XIRR(VSTACK({tc(Tx.FLOW)},{total}),VSTACK({tc(Tx.FLOW_DAY)},TODAY()))"
    return [
        (layout.TOTAL, t["total"], f"={total}", F_KRW),
        (layout.NET_IN, t["net_in"], f"=-SUM({tc(Tx.FLOW)})", F_KRW),
        (
            layout.XIRR,
            t["xirr"],
            f'=IFERROR(IF({layout.short_record()},{plain},{xirr}),"")',
            SIGNED_PCT,
        ),
        (layout.SP500, t["sp500"], "=" + _bench('"INDEXSP:.INX"'), SIGNED_PCT),
        (layout.KOSPI, t["kospi"], "=" + _bench('"KRX:KOSPI"'), SIGNED_PCT),
        *_chosen_cells(t),
        (
            layout.FROM_PEAK,
            t["from_peak"],
            f'=IF({days}=0,"",INDEX({drawdown},{days}))',
            SIGNED_PCT,
        ),
        (
            # Only the rows the totals count (#234): a row left out for its quantity or
            # its unknown currency has no type in the calculation.
            layout.FIRST_DAY,
            t["first_day"],
            f'=LET(m,IFERROR(MIN(FILTER({tc(Tx.DAY)},{tc(Tx.KIND)}<>"")),0),IF(m=0,"",m))',
            "yyyy-mm-dd",
        ),
        (
            layout.TWR,
            t["twr"],
            f'=IF({days}=0,"",INDEX({index},{days})-1)',
            SIGNED_PCT,
        ),
        (
            layout.MAX_DRAWDOWN,
            t["max_drawdown"],
            f'=IF({days}=0,"",MIN({drawdown}))',
            SIGNED_PCT,
        ),
        *_home_values(t),
    ]


def _home_values(t: Mapping[str, str]) -> list[tuple[layout.Cell, str, str, str]]:
    """The figures Home reads that no card holds (#493). The return rate is the gain over net
    deposits, the dashboard's "수익률" line, and is empty while net deposits are 0 or less.
    Today's change is the sum of the holdings' change (the dashboard's card), and its rate
    uses the card's denominator, the stocks' value a day ago (cash is left out); it is empty
    when that is 0, as with no quote. What was made is total assets less net deposits, the
    base's figure that the dashboard's card shows in the picked currency (#501)."""
    net, total, change = _here(layout.NET_IN), _here(layout.TOTAL), _here(layout.TODAY_CHANGE)
    stock = f"SUM({hc(Hold.VALUE_KRW)})"
    return [
        (layout.MADE, t["made"], f"={total}-{net}", F_KRW),
        (layout.RETURN_RATE, t["return_rate"],
         f'=IF(N({net})<=0,"",({total}-{net})/{net})', SIGNED_PCT),
        (layout.TODAY_CHANGE, t["today_change"], f"=SUM({hc(Hold.TODAY_KRW)})", F_KRW),
        (layout.TODAY_CHANGE_RATE, t["today_change_rate"],
         f'=IF({stock}-{change}=0,"",{change}/({stock}-{change}))', SIGNED_PCT),
    ]  # fmt: skip


def _app_blocks(ws: Worksheet) -> None:
    """The three blocks Home reads that are more than one cell (#493): each asset class held
    and cash with their shares of total assets, largest first, at most 8 rows (the spill
    leaves the rest empty); one short line per watch signal; and each part of the gain over
    the total gain, empty when that is 0 or less (decided 2026-12-15): over a negative total
    the shares turn their signs, and a part that lost would read as a gain."""
    t = LISTS
    classes, short_lines, parts = layout.CLASS_SHARES, layout.SIGNAL_SHORT, layout.PARTS_SHARE
    heads(ws, {classes.first_col: t["h_class_share"], short_lines.first_col: t["h_signal_short"],
               parts.first_col: t["h_part_share"]})  # fmt: skip
    cls, val, total = hc(Hold.CLASS), hc(Hold.VALUE_KRW), _here(layout.TOTAL)
    cash = f"({total}-SUM({val}))"
    # With no class at all, a one-cell array of "" (MAP takes arrays), which is no row below.
    held = f'IFERROR(UNIQUE(FILTER({cls},{cls}<>"")),{{""}})'
    amounts = f"VSTACK(MAP(k,LAMBDA(x,SUMIFS({val},{cls},x))),{cash})"
    # A class with no value now (sold out) and cash of 0 are no rows; under 0.005 of the
    # base counts as 0, so a sum's last digits do not make a cash row of "0.0%".
    rows = f"FILTER(HSTACK(n,IF({total}=0,0,a/{total})),ABS(a)>0.005)"
    for r in range(classes.first_row, classes.last_row + 1):
        put(ws, f"{classes.last_col}{r}", None, "0.0%", kind="help")
    put(
        ws,
        f"{classes.first_col}{classes.first_row}",
        f'=IFERROR(LET(k,{held},n,VSTACK(k,"{DASHBOARD["cash"]}"),a,{amounts},'
        f"ARRAY_CONSTRAIN(SORT({rows},2,FALSE),{classes.rows},{classes.cols})),)",
        kind="help",
    )
    # The class doughnut's numbers: the dashboard list's five shares, 0 where it has none.
    chart, shares = layout.CLASS_CHART, layout.CLASS_LIST_SHARES
    heads(ws, {chart.first_col: t["h_class_chart"]})
    board = sheet(sheet_name(Sheet.DASHBOARD))
    for i in range(chart.rows):
        source = f"{board}${shares.first_col}${shares.first_row + i}"
        put(ws, f"{chart.first_col}{chart.first_row + i}", f"=N({source})", "0.0%", kind="help")
    for i, formula in enumerate(dashboard.short_signals()):
        put(ws, f"{short_lines.first_col}{short_lines.first_row + i}", formula, kind="help")
    made = layout.PARTS
    heads(ws, {made.first_col: t["h_parts"]}, made.first_row - 1)
    for i, (label, formula) in enumerate(dashboard.gain_parts()):
        row = made.first_row + i
        put(ws, f"{made.first_col}{row}", label, kind="help")
        put(ws, f"{made.last_col}{row}", formula, F_KRW, kind="help")
    gain = layout.MADE.ref()
    for i in range(parts.rows):
        amount = f"{made.last_col}{made.first_row + i}"
        put(
            ws,
            f"{parts.first_col}{parts.first_row + i}",
            f'=IF(N({gain})<=0,"",N({amount})/{gain})',
            "0.0%",
            kind="help",
        )


def _signals(ws: Worksheet) -> None:
    """The dashboard's watch list in the order the app reads it (name, code, sentence), as
    the dashboard draws the code first (#498)."""
    area, codes = layout.SIGNALS, layout.SIGNAL_CODES
    head = area.first_row - 1
    cols = (area.first_col, "BB", area.last_col)
    heads(ws, {area.first_col: LISTS["h_signals"]}, head)
    dash = sheet(sheet_name(Sheet.DASHBOARD))
    sources = (layout.SIGNAL_NAME_COL, codes.first_col, layout.SIGNAL_TEXT_COL)
    for i in range(area.rows):
        for col, source in zip(cols, sources, strict=True):
            put(ws, f"{col}{area.first_row + i}", f"={dash}{source}{codes.first_row + i}",
                kind="help")  # fmt: skip


def _headings(ws: Worksheet) -> None:
    t = LISTS
    columns = {"A": "h_currency", "F": "h_account", "H": "h_kind", "I": "h_code", "J": "h_class",
               "L": "h_option", "M": "h_value", "Q": "h_rank", "R": "h_rank_row"}  # fmt: skip
    heads(ws, {col: t[key] for col, key in columns.items()})
    for col, key in (("AB", "h_day"), ("AC", "h_total"), ("AD", "h_net_in")):
        heads(ws, {col: f"{t['h_record']}\n{DAILY_ASSETS[key]}"})


def _name_lists(ws: Worksheet, base: str) -> None:
    """The currencies, the words for a type, the accounts and the classes."""
    for i, cur in enumerate(currencies(base)):
        put(ws, f"A{layout.CURRENCY_LIST.first_row + i}", cur, kind="help")
    aliases = layout.KIND_ALIASES
    for i, (word, kind) in enumerate(alias_rows()):
        put(ws, f"{aliases.first_col}{aliases.first_row + i}", word, kind="help")
        put(ws, f"{aliases.last_col}{aliases.first_row + i}", kind.value, kind="help")
    accounts = f"{layout.ACCOUNT_LIST.first_col}{layout.ACCOUNT_LIST.first_row}"
    # The accounts of the trades, then any a transfer only sends to (#75). One name for
    # those that differ only in case, as its first row spells it: the sums that read the
    # list ignore case, and UNIQUE would not. XMATCH takes no wildcard.
    named = f"VSTACK({tc(Tx.ACCOUNT)},{tc(Tx.MOVED_TO)})"
    first = "FILTER(n,XMATCH(n,n)=SEQUENCE(ROWS(n)))"
    put(ws, accounts, f'=IFERROR(LET(n,FILTER({named},{named}<>""),{first}),)', kind="help")
    held_class = hc(Hold.CLASS)
    classes = f'=IFERROR(UNIQUE(FILTER({held_class},{held_class}<>"")),)'
    put(ws, layout.CLASS_LIST.a1, classes, kind="help")


def _benchmarks(ws: Worksheet) -> None:
    bench = layout.BENCHMARKS
    for i, entry in enumerate(markets.BENCHMARKS):
        for col, word in zip("XYZ", entry, strict=True):
            put(ws, f"{col}{bench.first_row + i}", word, kind="help")


def _cash_and_core(ws: Worksheet) -> None:
    """Whether cash is tracked, then the cards' core figures."""
    t = LISTS
    deposit, fx_buy = Kind.DEPOSIT.value, Kind.FX_BUY.value
    track = layout.TRACK_CASH
    put(ws, f"A{track.row}", t["track_cash"], kind="help", bold=True)
    put(ws, track.a1, f'=IF(COUNTIF({tc(Tx.KIND)},"{deposit}")+COUNTIF({tc(Tx.KIND)},"{fx_buy}")>0,'
                      f'"{layout.TRACKED}","{layout.UNTRACKED}")', kind="help")  # fmt: skip
    for cell, label, formula, fmt in _core(t):
        put(ws, f"A{cell.row}", label, kind="help")
        put(ws, cell.a1, formula, fmt, bold=True)


def _warnings(ws: Worksheet) -> None:
    # The dashboard's warnings: each kind, then all of them joined, as the app reads (#300).
    full, kinds = layout.WARNING_FULL, layout.WARNING_KINDS
    put(ws, f"A{full.row}", LISTS["warnings"], kind="help")
    cells = [f"{kinds.first_col}{kinds.first_row + i}" for i in range(kinds.rows)]
    put(ws, full.a1, "=" + "&".join(cells), kind="help")
    for a1, formula in zip(cells, dashboard.warning_kinds(), strict=True):
        put(ws, a1, f"={formula}", kind="help")


def _options_and_ranks(ws: Worksheet) -> None:
    for name, options in layout.SPARK_OPTIONS:
        for i, (key, value) in enumerate(options):
            row = layout.SPARK[name].first_row + i
            put(ws, f"L{row}", key, kind="help")
            put(ws, f"M{row}", value, kind="help")
    for k in range(1, layout.RANK_ROW.rows + 1):
        row = layout.RANK_ROW.first_row + k - 1
        put(ws, f"Q{row}", k, kind="help", align="center")
        put(ws, f"R{row}", f"=IFERROR(MATCH({k},{hc(Hold.VALUE_RANK)},0),0)", "0", kind="help")


def _months(ws: Worksheet) -> None:
    t, m = LISTS, Month
    heads(ws, {m.MONTH: t["h_month"], m.NET_IN: t["h_in"], m.REALIZED: t["h_realized"],
               m.INCOME: t["h_income"]})  # fmt: skip
    deposit, withdrawal = Kind.DEPOSIT.value, Kind.WITHDRAWAL.value
    net_krw, month, kind_col = tc(Tx.NET_KRW), tc(Tx.MONTH), tc(Tx.KIND)
    realized, income = tc(Tx.REALIZED_KRW), tc(Tx.INCOME_KRW)
    for k in range(1, layout.MONTHS.rows + 1):
        row = layout.MONTHS.first_row + k - 1
        key = f"${m.MONTH}{row}"
        put(ws, f"{m.MONTH}{row}", f'=TEXT(EDATE(TODAY(),{k - 12}),"yyyy-mm")', kind="help")
        inflow = f'SUMIFS({net_krw},{month},{key},{kind_col},"{deposit}")'
        outflow = f'SUMIFS({net_krw},{month},{key},{kind_col},"{withdrawal}")'
        put(ws, f"{m.NET_IN}{row}", f"={inflow}-{outflow}", F_KRW, kind="help")
        put(ws, f"{m.REALIZED}{row}", f"=SUMIFS({realized},{month},{key})", F_KRW, kind="help")
        put(ws, f"{m.INCOME}{row}", f"=SUMIFS({income},{month},{key})", F_KRW, kind="help")


def _realized_by_month(ws: Worksheet) -> None:
    """Realised gain by year and month (#497): the same column and the same month key as
    `_months`, the trade's own day. Empty before the first trade's month, after this month
    and without a trade; 0 in a month with no sale."""
    area, year_col = layout.REALIZED_BY_MONTH, layout.REALIZED_YEAR_COL
    head = area.first_row - 1
    left = column_index_from_string(area.first_col)
    columns = [get_column_letter(left + n) for n in range(area.cols)]
    heads(ws, {year_col: LISTS["h_year"], **{col: str(n) for n, col in enumerate(columns, 1)}},
          head)  # fmt: skip
    first = _here(layout.FIRST_DAY)
    for n, col in enumerate(columns, 1):
        ws[f"{col}{head}"].value = n  # a number shown as "1월"
        ws[f"{col}{head}"].number_format = DIVIDENDS["month_fmt"]
    for back, row in enumerate(range(area.first_row, area.last_row + 1)):
        year = f"${year_col}{row}"
        put(ws, f"{year_col}{row}", f"=YEAR(TODAY())-{back}", "0", kind="help")
        for n, col in enumerate(columns, 1):
            outside = f"DATE({year},{n},1)>TODAY(),DATE({year},{n + 1},1)<={first}"
            total = f'SUMIFS({tc(Tx.REALIZED_KRW)},{tc(Tx.MONTH)},{year}&"-{n:02d}")'
            put(ws, f"{col}{row}",
                f'=IF(N({first})=0,"",IF(OR({outside}),"",{total}))', F_KRW,
                kind="help")  # fmt: skip


def build(ctx: Build) -> None:
    ws = ctx[Sheet.LISTS]
    paint(ws, 60, 20)
    title(ws, LISTS["title"], LISTS["sub"])
    _headings(ws)
    _name_lists(ws, ctx.base)
    _benchmarks(ws)
    _cash_and_core(ws)
    _warnings(ws)
    _options_and_ranks(ws)
    _months(ws)
    _app_blocks(ws)
    _realized_by_month(ws)
    _signals(ws)
