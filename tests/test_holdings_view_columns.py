"""The holdings view's columns for a phone (#347): the ones that say how a holding is doing
first, and a cost column. Google Sheets is not run: the tests read the built sheet's words,
formulas and formats."""

from __future__ import annotations

import pytest

from owlfolio.sheet import layout
from owlfolio.sheet.labels import Sheet, language, sheet_name
from owlfolio.sheet.layout import Hold
from shared_builds import Builds

FIRST, LAST = layout.HV_HELD.first_row, layout.HV_HELD.last_row
#: Each column's heading, in order, in both languages.
HEADS = {
    "ko": ["종목", "평가금액 (원)", "수익률", "평가손익 (원)", "오늘", "비중", "손익",
           "52주 위치\n(저점 ← → 고점)", "최근 3개월", "자산군 · 통화", "수량", "평균단가",
           "매입원가 (원)", "현재가", "계좌별 수량"],
    "en": ["Code", "Value (KRW)", "Return", "Gain (KRW)", "Today", "Share", "Gain bar",
           "52-week\nlow → high", "Last 3 months", "Class · currency", "Quantity",
           "Average cost", "Cost (KRW)", "Price", "By account"],
}  # fmt: skip


def _sheet(builds: Builds, lang: str):  # type: ignore[no-untyped-def]
    with language(lang):
        return builds.book(lang, sample=True)[sheet_name(Sheet.HOLDINGS_VIEW)]


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_headings_put_what_a_holding_is_doing_first(builds: Builds, lang: str) -> None:
    ws = _sheet(builds, lang)
    assert [ws[f"{c}{FIRST - 1}"].value for c in "BCDEFGHIJKLMNOP"] == HEADS[lang]


def test_a_cost_column_shows_each_held_codes_cost(builds: Builds) -> None:
    ws = _sheet(builds, "ko")
    with language("ko"):
        cost = layout.holdings(Hold.COST_KRW)
    for r in (FIRST, LAST):
        assert ws[f"N{r}"].value == f'=IF($R{r}=0,"",INDEX({cost},$R{r}))'
        assert ws[f"N{r}"].alignment.horizontal == "right"


def test_return_and_gain_are_coloured_as_a_rise_or_fall(builds: Builds) -> None:
    ws = _sheet(builds, "ko")
    assert f"D{FIRST}:E{LAST}" in {str(cf.sqref) for cf in ws.conditional_formatting}


def test_the_largest_card_reads_the_value_column(builds: Builds) -> None:
    """The largest code's share of the stock value reads the first row's value, now in C."""
    ws = _sheet(builds, "ko")
    share = [str(c.value) for row in ws.iter_rows(min_row=3, max_row=5) for c in row]
    assert any(f'=IF(N(C{FIRST})=0,"",C{FIRST}/SUM(' in s for s in share)
