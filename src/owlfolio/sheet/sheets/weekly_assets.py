"""The hidden weekly-assets sheet ("주별 자산"): the daily assets, a row a week (#494).

The days of the daily-assets sheet that end a week, a Sunday, and the last day, today, whatever
day it is: each with its total assets and net deposits, as that sheet has them, so that the
app and the charts read one point a week. The three columns pick the same days by one mask,
so a row is one day. Without a trade every row is empty.
"""

from __future__ import annotations

from .. import layout
from ..context import Build
from ..labels import DAILY_ASSETS, WEEKLY_ASSETS, Sheet
from ..style import F_KRW, column_format, heads, paint, put, put_arr, title

AREA = layout.WEEKLY_ASSETS


def _week_ends() -> str:
    """The mask over the history's days `d`: a Sunday, or the last day, today."""
    return f"(WEEKDAY(d,2)={layout.WEEK_END_DAY})+(d=MAX(d))>0"


def build(ctx: Build) -> None:
    ws, t, daily = ctx[Sheet.WEEKLY_ASSETS], WEEKLY_ASSETS, DAILY_ASSETS
    paint(ws, AREA.first_row, AREA.cols)
    title(ws, t["title"], t["sub"])
    day, total, net_in = layout.DAILY_COLS[:3]
    heads(ws, {AREA.first_col: daily["h_day"], "B": daily["h_total"], "C": daily["h_net_in"]})
    days, count = layout.history(day), layout.DAILY_COUNT.ref()
    for col, source, fmt in ((AREA.first_col, day, "yyyy-mm-dd"), ("B", total, F_KRW),
                             ("C", net_in, F_KRW)):  # fmt: skip
        body = f'IF({count}=0,"",LET(d,{days},FILTER({layout.history(source)},{_week_ends()})))'
        put_arr(ws, f"{col}{AREA.first_row}", body, fmt)
        column_format(ws, col, fmt)
    # Makes the rows a full history fills, as on the daily-assets sheet.
    put(ws, f"A{AREA.last_row + 1}", t["end"], kind="help")
