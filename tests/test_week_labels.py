"""The label column beside the weeks of the weekly sheets (#499), read as formula text."""

from __future__ import annotations

import pytest

from owlfolio.sheet import labels, labels_en, layout
from owlfolio.sheet.labels import Sheet
from shared_builds import Builds


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_label_cells_hold_a_label_only_on_the_first_week_and_each_january_and_july(
    builds: Builds, lang: str
) -> None:
    """A label cell is empty but on the first week and the first week of a January and a
    July: the formula reads the weeks beside it and writes `yyyy-mm` for those only. No
    spreadsheet is calculated here; the labels are looked at in Google Sheets."""
    book = builds.read(lang, sample=True)
    names = labels_en.SHEET_NAMES if lang == "en" else labels.SHEET_NAMES
    for sheet, label in ((Sheet.WEEKLY_ASSETS, layout.WEEKLY_LABELS),
                         (Sheet.WEEKLY_BENCH, layout.BENCH_LABELS)):  # fmt: skip
        ws = book[names[sheet]]
        text = str(ws[f"{label.first_col}{label.first_row}"].value)
        weeks = f"$A$5:$A${label.last_row}"
        assert text.startswith("=ARRAYFORMULA(IFERROR(MAP(")
        assert text.count(weeks) == 2  # the range mapped over, and the first week's minimum
        assert f"x=MIN({weeks})" in text
        assert "DAY(x)<=7" in text
        assert "MONTH(x)=1" in text
        assert "MONTH(x)=7" in text
        assert 'TEXT(x,"yyyy-mm")' in text
        # A heading over the column, in the sheet's language.
        assert ws[f"{label.first_col}{label.first_row - 1}"].value
