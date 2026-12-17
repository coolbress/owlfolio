"""The hidden weekly-benchmark sheet ("주별 벤치마크"): the index beside the portfolio (#495).

One row for each day of the weekly assets, found by the same mask: the index's close on that
day (or the last one before it), its return since the history's first day, and the portfolio's
time-weighted return since that day, the daily sheet's index minus 1. Both start on the later
of the first trade day and five years ago, so the last row's two returns are the ones the app
compares. The return is in the base when the pair of the index's currency gives a rate on that
day and now, as the dashboard's card does (#48), else in the index's own currency. Without a
trade, and for a ticker Google does not answer, the benchmark columns are empty.
"""

from __future__ import annotations

from openpyxl.utils import column_index_from_string

from .. import layout
from ..context import Build
from ..labels import WEEKLY_BENCH, Sheet
from ..style import F_FX, column_format, heads, paint, put, put_arr, title
from . import weekly_stats
from .lists import chosen
from .past_rates import history
from .weekly_assets import week_ends, week_labels

AREA = layout.WEEKLY_BENCHMARK
FIRST, HIST_LAST = layout.BENCH_HISTORY.first_row, layout.BENCH_HISTORY.last_row
#: The sheet's columns: the days, the three the app reads, and the two histories.
DAY, CLOSE, BENCH, MINE = "A", "B", "C", "D"
PRICE_DAY, PRICE, RATE_DAY, RATE = "F", "G", "H", "I"


def _here(cell: layout.Cell) -> str:
    return f"${cell.col}${cell.row}"


def _block(col: str) -> str:
    return f"${col}${FIRST}:${col}${AREA.last_row}"


def _table(day: str, value: str) -> str:
    """A history's rows as a table to look a day up in; "" without one."""
    days = f"${day}${FIRST}:${day}${HIST_LAST}"
    return f'IFERROR(FILTER(${day}${FIRST}:${value}${HIST_LAST},ISNUMBER({days})),"")'


def _first(day: str, value: str, start: str) -> str:
    """The history's first value, when it is within a week of the start, as the dashboard's
    card reads the first close; else ""."""
    return (f'IF(AND(ISNUMBER(${day}${FIRST}),N({start})>0),'
            f'IF(${day}${FIRST}<={start}+7,${value}${FIRST},""),"")')  # fmt: skip


def _cells() -> list[tuple[layout.Cell, str, str]]:
    start, base = layout.HISTORY_START.ref(), layout.BASE.ref()
    cur, tick = layout.BENCH_CUR.ref(), chosen()[1]
    pair = f'"CURRENCY:"&{cur}&{base}'
    close, rate_then = _here(layout.BENCH_START_CLOSE), _here(layout.BENCH_START_RATE)
    rate_now, price = _here(layout.BENCH_RATE_NOW), _here(layout.BENCH_PRICE_NOW)
    converted = f"ISNUMBER({rate_then})*ISNUMBER({rate_now})*({cur}<>{base})"
    change = (f'IF(OR({close}="",{price}=""),"",'
              f"{price}/{close}*IF({converted},{rate_now}/{rate_then},1)-1)")  # fmt: skip
    return [
        (layout.BENCH_CHANGE_5Y, change, "0.00%"),
        (layout.BENCH_START_CLOSE, _first(PRICE_DAY, PRICE, start), "#,##0.00"),
        (layout.BENCH_START_RATE,
         f'IF({cur}="","",IF({cur}={base},1,{_first(RATE_DAY, RATE, start)}))', F_FX),
        (layout.BENCH_RATE_NOW,
         f'IF(OR(N({start})=0,{cur}=""),"",IF({cur}={base},1,'
         f'IFERROR(GOOGLEFINANCE({pair}),"")))', F_FX),
        (layout.BENCH_PRICE_NOW,
         f'IF(N({start})=0,"",IFERROR(GOOGLEFINANCE({tick},"price"),""))', "#,##0.00"),
    ]  # fmt: skip


def _histories() -> list[tuple[str, str]]:
    start, base = layout.HISTORY_START.ref(), layout.BASE.ref()
    cur, tick = layout.BENCH_CUR.ref(), chosen()[1]
    pair = f'"CURRENCY:"&{cur}&{base}'
    closes = f'IF(N({start})=0,"",LET(s,{start},{history(tick)}))'
    none = f'OR(N({start})=0,{cur}="",{cur}={base})'
    rates = f'IF({none},"",LET(s,{start},{history(pair)}))'
    return [(PRICE_DAY, closes), (RATE_DAY, rates)]


def _columns() -> list[tuple[str, str, str]]:
    cur, base = layout.BENCH_CUR.ref(), layout.BASE.ref()
    close, rate_then = _here(layout.BENCH_START_CLOSE), _here(layout.BENCH_START_RATE)
    rate_now, price = _here(layout.BENCH_RATE_NOW), _here(layout.BENCH_PRICE_NOW)
    count, days = layout.DAILY_COUNT.ref(), layout.history(layout.DAILY_COLS[0])
    index = layout.history(layout.DAILY_RETURN_COLS[3])
    weekly = f'IF({count}=0,"",LET(d,{days},FILTER(d,{week_ends()})))'
    # A week that ends before the history's first day (the start on a weekend or a holiday)
    # takes the start's close and rate: 0 on the first day.
    closes = (f'IF({close}="","",LET(h,{_table(PRICE_DAY, PRICE)},MAP({_block(DAY)},'
              f'LAMBDA(x,IF(x="","",IF(x=TODAY(),{price},IFERROR(VLOOKUP(x,h,2,TRUE),{close})))))))'
              )  # fmt: skip
    converted = f"ISNUMBER({rate_then})*ISNUMBER({rate_now})*({cur}<>{base})"
    rate = f"IF(x=TODAY(),{rate_now},IFERROR(VLOOKUP(x,h,2,TRUE),{rate_then}))"
    bench = (f'IF({close}="","",LET(h,{_table(RATE_DAY, RATE)},c,{converted},'
             f"MAP({_block(DAY)},{_block(CLOSE)},LAMBDA(x,b,"
             f'IF(OR(x="",NOT(ISNUMBER(b))),"",IF(c,LET(r,{rate},'
             f'IF(ISNUMBER(r),b/{close}*r/{rate_then}-1,"")),b/{close}-1))))))')  # fmt: skip
    mine = f'IF({count}=0,"",LET(d,{days},ARRAYFORMULA(FILTER({index},{week_ends()})-1)))'
    return [
        (DAY, weekly, "yyyy-mm-dd"),
        (CLOSE, closes, "#,##0.00"),
        (BENCH, bench, "0.00%"),
        (MINE, mine, "0.00%"),
    ]


def build(ctx: Build) -> None:
    ws, t = ctx[Sheet.WEEKLY_BENCH], WEEKLY_BENCH
    paint(ws, FIRST, column_index_from_string(layout.STATS_DIFFERENCE.last_col))
    weekly_stats.write(ws)
    title(ws, t["title"], t["sub"])
    heads(ws, {DAY: t["h_day"], CLOSE: t["h_close"], BENCH: t["h_bench"], MINE: t["h_mine"],
               PRICE_DAY: t["h_day"], PRICE: t["h_price"], RATE_DAY: t["h_day"],
               RATE: t["h_rate"], layout.BENCH_LABELS.first_col: t["h_label"]})  # fmt: skip
    labels = layout.BENCH_LABELS
    days = layout.Area(Sheet.WEEKLY_BENCH, DAY, FIRST, DAY, AREA.last_row)
    put_arr(ws, f"{labels.first_col}{labels.first_row}", week_labels(days))
    for cell, formula, fmt in _cells():
        put(ws, cell.a1, "=" + formula, fmt, kind="help")
    for col, formula in _histories():
        put_arr(ws, f"{col}{FIRST}", formula, "yyyy-mm-dd")
        column_format(ws, col, "yyyy-mm-dd")
    for col, formula, fmt in _columns():
        put_arr(ws, f"{col}{FIRST}", formula, fmt)
        column_format(ws, col, fmt)
    put(ws, f"{PRICE}{FIRST}", None, "#,##0.00", kind="help")
    put(ws, f"{RATE}{FIRST}", None, F_FX, kind="help")
    # Makes the rows a full history fills, as on the past-rates sheet.
    put(ws, f"{DAY}{HIST_LAST + 1}", t["end"], kind="help")
