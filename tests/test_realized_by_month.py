"""#497: realised gain by year and month, named `owl_realized_by_month`.

The formulas of the built sheet are worked out by `sheet_eval` on the sample trades'
realised gains as the reference model books them, day by day, and compared with the model's
own total of each month. The trades' columns themselves are compared elsewhere.
"""

from __future__ import annotations

import calendar
from datetime import date
from typing import Any

import pytest

from owlfolio import sample
from owlfolio.reference import calculate
from owlfolio.sheet import layout
from owlfolio.sheet.labels import Sheet, language, sheet_name
from owlfolio.sheet.layout import Month, Tx
from owlfolio.sheet.sheets import contract
from shared_builds import Builds
from sheet_eval import evaluate, parse

AREA = layout.REALIZED_BY_MONTH
MONTH_COLS = ["AN", "AO", "AP", "AQ", "AR", "AS", "AT", "AU", "AV", "AW", "AX", "AY"]
FIRST_TRADE = min(t.day for t in sample.TRADES)


def realized_up_to(day: date) -> float:
    return calculate(sample.TRADES, "KRW", {"USD": 1400.0}, until=day).totals.realized


def month_total(year: int, month: int) -> float:
    """The reference model's realised gain of one month."""
    end = date(year, month, calendar.monthrange(year, month)[1])
    before = date.fromordinal(date(year, month, 1).toordinal() - 1)
    return realized_up_to(end) - realized_up_to(before)


class Lists:
    """The built sample's lists sheet, with the trades' two columns given."""

    def __init__(self, builds: Builds, today: date, first: date | None) -> None:
        with language("ko"):
            name = sheet_name(Sheet.LISTS)
            self.columns = (layout.trades(Tx.MONTH), layout.trades(Tx.REALIZED_KRW))
        self.ws = builds.read("ko", sample=True)[name]
        days = sorted({t.day for t in sample.TRADES})
        booked = [realized_up_to(d) for d in days]
        self.env: dict[str, Any] = {
            "TODAY": today.toordinal(),
            "$B$22": "" if first is None else first.toordinal(),
            "$A$1": [f"{d:%Y-%m}" for d in days],
            "$A$2": [now - before for before, now in zip([0.0, *booked], booked, strict=False)],
        }

    def value(self, cell: str) -> Any:
        # The two trades' columns end where the trades do; each is given as one block.
        text = self.ws[cell].value
        for column, block in zip(self.columns, ("$A$1", "$A$2"), strict=True):
            text = text.replace(column, block)
        return evaluate(parse(text), self.env)

    def table(self) -> dict[int, list[Any]]:
        """The three rows, year to twelve cells."""
        out: dict[int, list[Any]] = {}
        for row in range(AREA.first_row, AREA.last_row + 1):
            year = int(self.value(f"{layout.REALIZED_YEAR_COL}{row}"))
            self.env[f"$AM{row}"] = float(year)
            out[year] = [self.value(f"{col}{row}") for col in MONTH_COLS]
        return out


def test_the_name_is_read_3_by_12_and_the_version_is_unchanged() -> None:
    [entry] = [e for e in contract.ENTRIES if e.name == "owl_realized_by_month"]
    assert (entry.app, entry.shape) == ("read", (3, 12))
    assert contract.CONTRACT_VERSION == 8


def test_each_month_of_the_sample_is_the_reference_models(builds: Builds) -> None:
    rows = Lists(builds, date(2026, 12, 16), FIRST_TRADE).table()
    assert list(rows) == [2026, 2025, 2024]  # newest first
    assert rows[2026] == [pytest.approx(month_total(2026, m), abs=0.01) for m in range(1, 13)]
    assert rows[2025] == rows[2024] == [""] * 12  # years before the first trade
    # Worked by hand: 20 shares of KRX:005930 sold on 2026-10-21 for 1,484,000 less a fee
    # of 3,100, at the average cost of 80 shares bought for 5,605,840.
    assert rows[2026][9] == pytest.approx(1_484_000 - 3_100 - 5_605_840 / 80 * 20)
    assert rows[2026][0] == 0  # a month with trades and no sale


def test_the_last_twelve_months_add_up_to_owl_months(builds: Builds) -> None:
    lists = Lists(builds, date(2026, 12, 16), FIRST_TRADE)
    total = 0.0
    for month, row in enumerate(range(layout.MONTHS.first_row, layout.MONTHS.last_row + 1), 1):
        lists.env[f"$S{row}"] = f"2026-{month:02d}"  # the 12 months up to today
        total += lists.value(f"{Month.REALIZED}{row}")
    assert total == pytest.approx(sum(lists.table()[2026]))


def test_months_outside_the_record_are_empty(builds: Builds) -> None:
    rows = Lists(builds, date(2027, 3, 10), date(2026, 3, 15)).table()
    assert rows[2027] == [0, 0, 0] + [""] * 9  # this month counts, the ones to come do not
    assert rows[2026][:3] == ["", "", pytest.approx(month_total(2026, 3))]
    assert rows[2025] == [""] * 12
    blank = Lists(builds, date(2027, 3, 10), None).table()
    assert list(blank.values()) == [[""] * 12] * 3
