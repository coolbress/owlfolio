"""The statistics of the weekly series (#496), on the weekly-benchmark sheet beside it.

Seven for the portfolio and the same seven for the benchmark, and their differences. Each
level is 1 plus the return since the history's first day, one per row of the weekly series,
with a level of 1 at that day; a return is a row's level over the row before. Fewer than
`STATS_MIN_DAYS` of history leaves every cell empty; under a year leaves CAGR and Sharpe
empty. The rules are in docs/builder/calculation-rules.md.
"""

from __future__ import annotations

from openpyxl.worksheet.worksheet import Worksheet

from .. import layout
from ..labels import WEEKLY_BENCH
from ..style import heads, put, put_arr

LABEL, PORTFOLIO, BENCHMARK, DIFFERENCE = "J", "K", "L", "M"
FIRST = layout.STATS_PORTFOLIO.first_row
#: Each statistic's words and how it is shown, in the order of the named ranges.
STATS = (("s_cagr", "0.00%"), ("s_max_drawdown", "0.00%"), ("s_drawdown", "0.00%"),
         ("s_volatility", "0.00%"), ("s_sharpe", "0.00"), ("s_worst_month", "0.00%"),
         ("s_up_months", "0.0%"))  # fmt: skip
#: The row of the plain return difference, under the statistics.
RETURN_ROW = layout.RETURN_DIFFERENCE.row


def _series(col: str) -> str:
    """The seven statistics of the return column `col` of the weekly series, as one spill."""
    last = layout.WEEKLY_BENCHMARK.last_row
    days, returns = f"$A${FIRST}:$A${last}", f"${col}${FIRST}:${col}${last}"
    start, rf = layout.HISTORY_START.ref(), layout.RISK_FREE.ref()
    blank = f'IF(N({start})=0,""'
    return (
        f"{blank},IFERROR(LET(dt,FILTER({days},ISNUMBER({returns})),"
        f"lv,ARRAYFORMULA(1+FILTER({returns},ISNUMBER({returns}))),"
        f'cnt,ROWS(lv),span,MAX(dt)-{start},IF(span<{layout.STATS_MIN_DAYS},"",LET('
        "wr,ARRAYFORMULA(lv/ARRAY_CONSTRAIN(VSTACK(1,lv),cnt,1)-1),"
        "dd,ARRAYFORMULA(lv/SCAN(1,lv,LAMBDA(p,x,MAX(p,x)))-1),"
        f'cg,IF(span<{layout.STATS_YEAR},"",INDEX(lv,cnt)^({layout.STATS_YEAR}/span)-1),'
        "vol,STDEV(wr)*SQRT(52),"
        "mk,ARRAYFORMULA(YEAR(dt)*12+MONTH(dt)),"
        # The last row of each calendar month.
        "me,FILTER(lv,MAP(SEQUENCE(cnt),LAMBDA(i,IF(i=cnt,TRUE,INDEX(mk,i)<>INDEX(mk,i+1))))),"
        "mr,ARRAYFORMULA(me/ARRAY_CONSTRAIN(VSTACK(1,me),ROWS(me),1)-1),"
        f'sh,IF(cg="","",IF(AND(ISNUMBER({rf}),vol>0.000001),(cg-{rf})/vol,"")),'
        "VSTACK(cg,MIN(dd),INDEX(dd,cnt),vol,sh,MIN(mr),SUMPRODUCT(--(mr>0))/ROWS(mr))"
        '))),""))'
    )


def write(ws: Worksheet) -> None:
    """The statistics block, J4:M12."""
    t = WEEKLY_BENCH
    heads(ws, {LABEL: t["h_stat"], PORTFOLIO: t["h_portfolio"], BENCHMARK: t["h_benchmark"],
               DIFFERENCE: t["h_difference"]})  # fmt: skip
    for row, (key, fmt) in enumerate(STATS, start=FIRST):
        put(ws, f"{LABEL}{row}", t[key], kind="help")
        for col in (PORTFOLIO, BENCHMARK, DIFFERENCE):
            put(ws, f"{col}{row}", None, fmt)
    put_arr(ws, f"{PORTFOLIO}{FIRST}", _series("D"), STATS[0][1])
    put_arr(ws, f"{BENCHMARK}{FIRST}", _series("C"), STATS[0][1])
    last = layout.STATS_PORTFOLIO.last_row
    one, two = f"{PORTFOLIO}{FIRST}:{PORTFOLIO}{last}", f"{BENCHMARK}{FIRST}:{BENCHMARK}{last}"
    both = f"ISNUMBER({one})*ISNUMBER({two})"
    put_arr(ws, f"{DIFFERENCE}{FIRST}", f'IF({both},{one}-{two},"")', STATS[0][1])
    # The plain return over the whole history: the portfolio's and the benchmark's, and
    # the portfolio's minus the benchmark's.
    twr, change = layout.TWR.ref(), f"$A${layout.BENCH_CHANGE_5Y.row}"
    put(ws, f"{LABEL}{RETURN_ROW}", t["s_return"], kind="help")
    put(ws, f"{PORTFOLIO}{RETURN_ROW}", f"={twr}", "0.00%")
    put(ws, f"{BENCHMARK}{RETURN_ROW}", f"={change}", "0.00%")
    mine, theirs = f"{PORTFOLIO}{RETURN_ROW}", f"{BENCHMARK}{RETURN_ROW}"
    put(ws, layout.RETURN_DIFFERENCE.a1,
        f'=IF(ISNUMBER({mine})*ISNUMBER({theirs}),{mine}-{theirs},"")', "0.00%")  # fmt: skip
