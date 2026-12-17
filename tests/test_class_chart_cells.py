"""The numbers the class doughnut reads (#499), as formula text of the built workbook."""

from __future__ import annotations

import pytest

from owlfolio.sheet import labels, labels_en, layout
from owlfolio.sheet.labels import Sheet
from shared_builds import Builds


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_class_doughnut_numbers_are_the_list_shares_as_numbers(
    builds: Builds, lang: str
) -> None:
    """A blank sheet's list holds "" in every share, over which Google Sheets writes its text
    for a chart with no data; `N` makes each a number, 0 where there is none, as the currency
    doughnut's numbers are. The dashboard's own shares stay as they are."""
    book = builds.read(lang, sample=True)
    names = labels_en.SHEET_NAMES if lang == "en" else labels.SHEET_NAMES
    numbers, shares = layout.CLASS_CHART, layout.CLASS_LIST_SHARES
    board, lists = book[names[Sheet.DASHBOARD]], book[names[Sheet.LISTS]]
    for i in range(numbers.rows):
        want = f"=N('{names[Sheet.DASHBOARD]}'!${shares.first_col}${shares.first_row + i})"
        assert lists[f"{numbers.first_col}{numbers.first_row + i}"].value == want
        assert str(board[f"{shares.first_col}{shares.first_row + i}"].value).startswith("=IF(O")
    assert lists[f"{numbers.first_col}{numbers.first_row - 1}"].value  # a heading
