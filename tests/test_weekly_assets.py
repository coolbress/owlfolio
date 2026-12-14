"""#494: the weekly series of total assets and net deposits, named `owl_weekly`.

Read as formula text from the built workbook: no spreadsheet is calculated here, so the
values are looked at in Google Sheets. The days it would hold are counted in Python.
"""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from openpyxl.worksheet.worksheet import Worksheet

from owlfolio.sheet import labels, labels_en, layout
from owlfolio.sheet.labels import Sheet, language
from owlfolio.sheet.sheets import contract
from shared_builds import Builds

LANGS = ["ko", "en"]


def weekly(lang: str, builds: Builds) -> Worksheet:
    names = labels_en.SHEET_NAMES if lang == "en" else labels.SHEET_NAMES
    return builds.read(lang, sample=True)[names[Sheet.WEEKLY_ASSETS]]


def test_owl_weekly_is_read_262_rows_by_3_and_the_version_is_unchanged() -> None:
    [entry] = [e for e in contract.ENTRIES if e.name == "owl_weekly"]
    assert (entry.app, entry.shape) == ("read", (262, 3))
    assert contract.CONTRACT_VERSION == 8


@pytest.mark.parametrize("lang", LANGS)
def test_the_weekly_sheet_follows_the_daily_one_and_is_hidden(lang: str, builds: Builds) -> None:
    book = builds.read(lang, sample=True)
    names = labels_en.SHEET_NAMES if lang == "en" else labels.SHEET_NAMES
    order = book.sheetnames
    assert order.index(names[Sheet.WEEKLY_ASSETS]) == order.index(names[Sheet.DAILY_ASSETS]) + 1
    assert book[names[Sheet.WEEKLY_ASSETS]].sheet_state == "hidden"


@pytest.mark.parametrize("lang", LANGS)
def test_each_column_picks_the_sundays_and_today_from_the_daily_sheet_by_one_mask(
    lang: str, builds: Builds
) -> None:
    ws, area = weekly(lang, builds), layout.WEEKLY_ASSETS
    with language(lang):
        days, count = layout.history("A"), layout.DAILY_COUNT.ref()
        sources = [layout.history(col) for col in layout.DAILY_COLS[:3]]
    mask = f"(WEEKDAY(d,2)={layout.WEEK_END_DAY})+(d=MAX(d))>0"
    assert layout.WEEK_END_DAY == 7  # Sunday, by `WEEKDAY(day,2)`
    for col, source in zip("ABC", sources, strict=True):
        formula = ws[f"{col}{area.first_row}"].value
        assert formula == f'=ARRAYFORMULA(IF({count}=0,"",LET(d,{days},FILTER({source},{mask}))))'
    # Nothing is written below the first cell of a column: the filter spills, and rows past the
    # history stay empty (the note that holds the last row is in column A below the block).
    below = [
        ws[f"{col}{r}"].value for col in "ABC" for r in range(area.first_row + 1, area.last_row + 1)
    ]
    assert below == [None] * len(below)


def week_ends(start: date, today: date) -> list[date]:
    """The rows the sheet holds for a history from `start` to `today`: its Sundays, and today."""
    days = (start + timedelta(n) for n in range((today - start).days + 1))
    return [d for d in days if d.isoweekday() == layout.WEEK_END_DAY or d == today]


def five_years_before(today: date) -> date:
    """`EDATE(TODAY(),-60)`: the same day five years back, the 28th for a 29 February."""
    try:
        return today.replace(year=today.year - layout.HISTORY_YEARS)
    except ValueError:
        return today.replace(year=today.year - layout.HISTORY_YEARS, day=28)


def test_262_rows_hold_five_years_of_weeks_for_any_day_and_are_all_used_for_some() -> None:
    longest = 0
    for n in range(366 * 40):
        today = date(2010, 1, 1) + timedelta(n)
        longest = max(longest, len(week_ends(five_years_before(today), today)))
    assert longest == layout.WEEKS


def test_what_a_short_history_gives() -> None:
    sunday, monday, today = date(2026, 12, 13), date(2026, 12, 14), date(2026, 12, 15)
    assert today.isoweekday() == 2  # a Tuesday
    # The first trade this week (a Monday), today a Tuesday: one row, today.
    assert week_ends(monday, today) == [today]
    # The first trade on a Sunday: that Sunday, then today.
    assert week_ends(sunday, today) == [sunday, today]
    # The first trade today: one row, today (a Sunday today is not twice).
    assert week_ends(today, today) == [today]
    assert week_ends(sunday, sunday) == [sunday]
