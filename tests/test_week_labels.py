"""The label column beside the weeks of the weekly sheets (#499).

The formula text is read from the built workbook and worked out by `sheet_eval` on given
weeks; it is not Google Sheets, where the labels are looked at.
"""

from __future__ import annotations

import re
from datetime import date, timedelta

import pytest

from owlfolio.sheet import labels, labels_en, layout
from owlfolio.sheet.labels import Sheet
from shared_builds import Builds
from sheet_eval import evaluate, parse

LABELS = ((Sheet.WEEKLY_ASSETS, layout.WEEKLY_LABELS), (Sheet.WEEKLY_BENCH, layout.BENCH_LABELS))
ROWS = layout.WEEKS


def formulas(builds: Builds, lang: str) -> list[tuple[str, layout.Area]]:
    book = builds.read(lang, sample=True)
    names = labels_en.SHEET_NAMES if lang == "en" else labels.SHEET_NAMES
    return [
        (str(book[names[sheet]][f"{label.first_col}{label.first_row}"].value), label)
        for sheet, label in LABELS
    ]


def worked_out(text: str, weeks: list[date]) -> list[str]:
    """The labels the formula gives for `weeks` in its first rows and empty cells below."""
    [block] = set(re.findall(r"\$A\$5:\$A\$\d+", text))
    cells: list[object] = [float(d.toordinal()) for d in weeks] + [""] * (ROWS - len(weeks))
    return [str(x) for x in evaluate(parse(text), {block: cells})][: len(weeks)]


def sundays_and_today(first: date, today: date) -> list[date]:
    """The weekly sheets' rows: every Sunday from `first`, and `today`, which is not one."""
    out, day = [], first + timedelta(days=(6 - first.weekday()) % 7)
    while day <= today:
        out.append(day)
        day += timedelta(days=7)
    return out + ([today] if out[-1] != today else [])


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_label_cells_are_one_formula_with_a_heading(builds: Builds, lang: str) -> None:
    book = builds.read(lang, sample=True)
    names = labels_en.SHEET_NAMES if lang == "en" else labels.SHEET_NAMES
    for (text, label), (sheet, _) in zip(formulas(builds, lang), LABELS, strict=True):
        assert text.startswith("=ARRAYFORMULA(IFERROR(MAP(")
        assert "DAY(" not in text  # a label is by the month's first row, not by a day number
        assert book[names[sheet]][f"{label.first_col}{label.first_row - 1}"].value


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_a_month_is_labelled_once_and_only_the_first_row_january_and_july(
    builds: Builds, lang: str
) -> None:
    """The last row is today, not a Sunday: a Sunday on 2027-01-03 and today on 2027-01-06
    are both in January's first week, and only the first of them is labelled. The first row
    is always labelled; after it, only a January and a July."""
    weeks = sundays_and_today(date(2026, 3, 1), date(2027, 1, 6))
    assert weeks[-2:] == [date(2027, 1, 3), date(2027, 1, 6)]
    for text, _ in formulas(builds, lang):
        given = worked_out(text, weeks)
        shown = [(d, g) for d, g in zip(weeks, given, strict=True) if g]
        assert [g for _, g in shown] == ["2026-03", "2026-07", "2027-01"]
        assert shown[-1][0] == date(2027, 1, 3)  # the Sunday, not today
        assert given[-1] == ""
        assert len([g for g in given if g]) == len({g for g in given if g})


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_today_alone_in_a_july_or_a_january_is_labelled_when_no_sunday_came_before_it(
    builds: Builds, lang: str
) -> None:
    """A history that ends on the 1st has no Sunday in that month yet: the row is today's,
    and it is the first of its month, so it is labelled; the Sunday after it, if there were
    one, would not be. A one-row history is labelled too."""
    for text, _ in formulas(builds, lang):
        weeks = sundays_and_today(date(2026, 12, 20), date(2027, 1, 1))
        assert weeks == [date(2026, 12, 20), date(2026, 12, 27), date(2027, 1, 1)]
        assert worked_out(text, weeks) == ["2026-12", "", "2027-01"]
        assert worked_out(text, [date(2026, 5, 14)]) == ["2026-05"]
