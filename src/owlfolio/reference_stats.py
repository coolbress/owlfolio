"""The statistics of a weekly series in plain Python, independent of the sheet's formulas (#496).

The daily returns of `reference_daily` give the weekly series, and the series the seven
figures. The rules are in docs/builder/calculation-rules.md, "Statistics of the weekly series".
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from itertools import pairwise
from statistics import stdev

from .reference_daily import DayReturn

#: Less history than this and every statistic is empty.
MIN_DAYS = 35
#: Less history than this and CAGR and Sharpe are empty: a short gain is not annualised.
YEAR = 365


def weekly_series(rows: Sequence[DayReturn]) -> list[tuple[date, float]]:
    """Each Sunday of `rows` and the last row, today, with its return since the first row."""
    return [
        (row.day, row.index - 1)
        for row in rows
        if row.day.weekday() == 6 or row.day == rows[-1].day
    ]


def statistics_of(
    points: Sequence[tuple[date, float]], start: date, risk_free: float | None
) -> list[float | None]:
    """CAGR, maximum drawdown, current drawdown, volatility, Sharpe, worst month and the
    share of months up of `points`: each week's last day and its return since `start`."""
    nothing: list[float | None] = [None] * 7
    if not points or (points[-1][0] - start).days < MIN_DAYS:
        return nothing
    levels = [1.0] + [1 + change for _, change in points]
    weekly = [now / before - 1 for before, now in pairwise(levels)]
    drawdowns = [level / max(levels[: n + 1]) - 1 for n, level in enumerate(levels)][1:]
    span = (points[-1][0] - start).days
    cagr = levels[-1] ** (YEAR / span) - 1 if span >= YEAR else None
    volatility = stdev(weekly) * 52**0.5
    sharpe = None
    if cagr is not None and risk_free is not None and volatility > 1e-6:
        sharpe = (cagr - risk_free) / volatility
    ends = {(day.year, day.month): 1 + change for day, change in points}  # the month's last row
    month_ends = [1.0, *ends.values()]
    months = [now / before - 1 for before, now in pairwise(month_ends)]
    up = sum(m > 0 for m in months) / len(months)
    return [cagr, min(drawdowns), drawdowns[-1], volatility, sharpe, min(months), up]
