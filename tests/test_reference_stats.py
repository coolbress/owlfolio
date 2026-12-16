"""#496: `owlfolio.reference_stats` against series worked out by hand, and against the sheet.

The sheet's side is its own formula text, worked out by `sheet_eval` on the same series the
model is given. The series is the sample trades' through `reference_daily`, with made-up
closes and rates: the sample's real ones are Google's.
"""

from __future__ import annotations

from datetime import date, timedelta
from math import sin
from typing import Any

import pytest

from owlfolio import sample
from owlfolio.reference_daily import daily_assets, returns
from owlfolio.reference_stats import statistics_of, weekly_series
from owlfolio.sheet import layout
from owlfolio.sheet.labels import Sheet, language, sheet_name
from shared_builds import Builds
from sheet_eval import evaluate, parse

START = date(2025, 1, 1)
FIRST = layout.STATS_PORTFOLIO.first_row
ROWS = layout.WEEKS


def weeks(changes: list[float]) -> list[tuple[date, float]]:
    """Sundays from 2025-01-05, each with the return since the start."""
    return [(date(2025, 1, 5) + timedelta(weeks=n), r) for n, r in enumerate(changes)]


def sample_series(today: date) -> tuple[date, list[tuple[date, float]]]:
    """The sample trades' first day and weekly series up to `today`."""
    trades = sample.TRADES
    start = min(t.day for t in trades)
    days = [start + timedelta(days=n) for n in range((today - start).days + 1)]
    closes = {
        t.code: {d: t.amount / t.quantity * (1 + 0.2 * sin(d.toordinal() / 40)) for d in days}
        for t in trades
        if t.code and t.amount and t.quantity
    }
    rates = {"USD": 1300.0}  # the sample's one foreign currency
    rows = daily_assets(trades, days, closes, today=rates).rows
    return start, weekly_series(returns(rows))


def sheet_statistics(
    builds: Builds, start: date, points: list[tuple[date, float]], risk_free: float | None
) -> list[Any]:
    """The sheet's seven for `points` as the portfolio's column: its own formula, worked out."""
    with language("ko"):
        name = sheet_name(Sheet.WEEKLY_BENCH)
        began, rate = layout.HISTORY_START.ref(), layout.RISK_FREE.ref()
    value = builds.read("ko", sample=True)[name][f"K{FIRST}"].value
    last = layout.WEEKLY_BENCHMARK.last_row
    blank = [""] * (ROWS - len(points))
    env = {
        f"$A${FIRST}:$A${last}": [d.toordinal() for d, _ in points] + blank,
        f"$D${FIRST}:$D${last}": [r for _, r in points] + blank,
        began: start.toordinal(),
        rate: "" if risk_free is None else risk_free,
    }
    out = evaluate(parse(str(getattr(value, "text", value))), env)
    seven = out if isinstance(out, list) else [out] * 7
    return [None if x == "" else x for x in seven]


SERIES = {
    "the sample, under a year": (*sample_series(date(2026, 12, 16)), 0.03),
    "the sample, over a year": (*sample_series(date(2027, 12, 16)), 0.03),
    "no risk-free rate": (*sample_series(date(2027, 12, 16)), None),
    "under 35 days": (START, weeks([0.01, 0.02, 0.03, 0.04]), 0.03),
    "no volatility": (START, weeks([0.0] * 60), 0.03),
    "today without a price": (START, weeks([0.1, -0.2, 0.05, 0.3, -0.1, 0.2, 0.25]), 0.03),
}


@pytest.mark.parametrize("case", SERIES)
def test_the_sheets_formula_and_the_model_agree(case: str, builds: Builds) -> None:
    start, points, risk_free = SERIES[case]
    model = statistics_of(points, start, risk_free)
    sheet = sheet_statistics(builds, start, points, risk_free)
    assert sheet == [None if x is None else pytest.approx(x, abs=1e-9) for x in model]


def test_the_series_the_cases_are_about() -> None:
    filled = {case: [x is not None for x in statistics_of(p, s, r)] for case, (s, p, r)
              in SERIES.items()}  # fmt: skip
    a_year = [True] * 7
    under = [False, True, True, True, False, True, True]  # no CAGR, no Sharpe
    assert filled["the sample, under a year"] == under
    assert filled["the sample, over a year"] == a_year
    no_sharpe = [*a_year[:4], False, *a_year[5:]]
    assert filled["no risk-free rate"] == no_sharpe
    assert filled["under 35 days"] == [False] * 7
    assert filled["no volatility"] == no_sharpe


def test_the_model_on_a_series_worked_out_by_hand() -> None:
    # Six Sundays: levels 1.10, 0.99, 1.00, 1.20, 1.14, 1.20 (January to February 9).
    cagr, deepest, now, volatility, sharpe, worst, up = statistics_of(
        weeks([0.10, -0.01, 0.0, 0.20, 0.14, 0.20]), START, 0.03
    )
    assert (cagr, sharpe) == (None, None)  # under a year
    assert deepest == pytest.approx(0.99 / 1.10 - 1)  # -10%, the fall from the first high
    assert now == pytest.approx(0.0)  # today's level is the high again
    assert volatility is not None
    assert volatility > 0
    # January ends at the level of the 26th (1.20), February at the 9th's (1.20): +20%, 0%.
    assert worst == pytest.approx(0.0)
    assert up == pytest.approx(0.5)
