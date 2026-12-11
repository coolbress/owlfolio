"""The holdings view for a phone (#347): one totals row under the headings in place of the
cards, with the bar, headings and totals frozen. Google Sheets is not run: the tests read the
built sheet's words, formulas and formats."""

from __future__ import annotations

import pytest

from owlfolio.sheet import layout
from owlfolio.sheet.labels import Sheet, language, sheet_name
from owlfolio.sheet.layout import Hold
from shared_builds import Builds

FIRST = layout.HV_HELD.first_row
HEAD, TOTAL, WARNING = 2, 3, 4


def _sheet(builds: Builds, lang: str):  # type: ignore[no-untyped-def]
    with language(lang):
        return builds.book(lang, sample=True)[sheet_name(Sheet.HOLDINGS_VIEW)]


def test_the_rows_above_the_table_are_headings_totals_and_warning() -> None:
    assert FIRST == WARNING + 1


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_totals_row_sums_what_the_cards_showed(builds: Builds, lang: str) -> None:
    """The same sums of the holdings sheet the cards made, so codes past the 40 rows count."""
    ws = _sheet(builds, lang)
    with language(lang):
        value, cost = (f"SUM({layout.holdings(c)})" for c in (Hold.VALUE_KRW, Hold.COST_KRW))
        today = f"SUM({layout.holdings(Hold.TODAY_KRW)})"
        count = f'COUNTIF({layout.holdings(Hold.QTY)},">0")'
    t = TOTAL
    assert ws[f"C{t}"].value == f"={value}"
    assert ws[f"N{t}"].value == f"={cost}"
    assert ws[f"E{t}"].value == f"=C{t}-N{t}"
    assert ws[f"D{t}"].value == f'=IF(N(N{t})=0,"",E{t}/N{t})'
    assert ws[f"F{t}"].value == f"={today}"
    words = {"ko": f'="합계 · "&{count}&"종목"',
             "en": f'="Total · "&{count}&IF({count}=1," code"," codes")'}  # fmt: skip
    assert ws[f"B{t}"].value == words[lang]
    for c in "BCDEFN":
        assert ws[f"{c}{t}"].font.b, c
    for c in "CDEFN":
        assert ws[f"{c}{t}"].alignment.horizontal == "right", c


def test_the_totals_gain_return_and_today_are_coloured_as_the_table_is(builds: Builds) -> None:
    ws = _sheet(builds, "ko")
    assert f"D{TOTAL}:F{TOTAL}" in {str(cf.sqref) for cf in ws.conditional_formatting}


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_cards_and_the_table_title_are_gone(builds: Builds, lang: str) -> None:
    ws = _sheet(builds, lang)
    words = {"ko": ("보유 종목 수", "가장 큰 종목", "확정한 돈", "지금 들고 있는 종목"),
             "en": ("Codes held", "Largest code", "Locked in", "Codes held now")}[lang]  # fmt: skip
    above = [str(ws.cell(r, c).value) for r in range(2, FIRST) for c in range(1, 19)]
    for word in words:
        assert not any(cell.startswith(word) for cell in above), word


def test_the_warning_line_is_under_the_totals_outside_the_frozen_band(builds: Builds) -> None:
    ws = _sheet(builds, "ko")
    assert str(ws[f"B{WARNING}"].value).startswith("=")
    assert f"B{WARNING}:P{WARNING}" in {str(m) for m in ws.merged_cells.ranges}
    assert ws.freeze_panes == f"A{WARNING}"
