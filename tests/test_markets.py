"""The dashboard's market strip (#48, piece 1): S&P 500 and NASDAQ always, then the base's own
indexes, then the rate of the largest foreign currency held; each shows its name, its price
and its change since the previous close, with no chart.

Seams: the ticker table (`owlfolio.markets`), and the built workbook saved and read back
(the strip's cells and formulas). Which tickers Google Finance answers for, and the values
shown, are seen in Google Sheets only: no test computes a formula.
"""

from __future__ import annotations

import re

import pytest

from owlfolio import markets
from owlfolio.sheet import layout
from owlfolio.sheet.labels import Sheet, language, sheet_name
from shared_builds import Builds

#: The ticket's table (#48): what each base's strip shows before the rate, in order.
EXPECTED = {
    # No KOSDAQ: Google Finance answers for no ticker of it (#48, decided 2026-12-12).
    "KRW": ["S&P 500", "NASDAQ", "KOSPI"],
    "JPY": ["S&P 500", "NASDAQ", "Nikkei 225", "TOPIX"],
    # Euro Stoxx 50, DAX and CAC 40 with the rate would be six: the first two stay.
    "EUR": ["S&P 500", "NASDAQ", "Euro Stoxx 50", "DAX"],
    "USD": ["S&P 500", "NASDAQ", "Dow"],
}
#: The strip's slots start at column B, two columns each and a column between.
SLOT_COLUMNS = ["B", "E", "H", "K", "N"]


@pytest.mark.parametrize("base", EXPECTED)
def test_each_base_shows_the_ticket_s_indexes_in_order(base: str) -> None:
    assert [name for name, _ in markets.strip(base)] == EXPECTED[base]


def test_the_always_shown_indexes_have_the_tickers_the_dashboard_used() -> None:
    assert markets.strip("USD")[:2] == (
        ("S&P 500", "INDEXSP:.INX"),
        ("NASDAQ", "INDEXNASDAQ:.IXIC"),
    )


def test_every_ticker_is_an_exchange_and_a_symbol_and_none_repeats() -> None:
    tickers = [tick for base in markets.BASE_INDEXES for _, tick in markets.strip(base)]
    assert all(re.fullmatch(r"[A-Z]+:\.?[A-Z0-9]+", tick) for tick in tickers)
    for base in markets.BASE_INDEXES:
        shown = markets.strip(base)
        assert len({tick for _, tick in shown}) == len(shown)


def test_a_strip_with_its_rate_never_has_more_slots_than_the_dashboard_has() -> None:
    assert all(len(markets.strip(base)) + 1 <= markets.SLOTS for base in markets.BASE_INDEXES)


@pytest.mark.parametrize("lang", ["ko", "en"])
@pytest.mark.parametrize("base", EXPECTED)
def test_the_dashboard_strip_follows_the_base(builds: Builds, lang: str, base: str) -> None:
    ws = builds.read(lang, base=base)
    with language(lang):
        dash = ws[sheet_name(Sheet.DASHBOARD)]
    shown = EXPECTED[base]
    assert [dash[f"{col}3"].value for col in SLOT_COLUMNS[: len(shown)]] == shown
    for (name, tick), col in zip(markets.strip(base), SLOT_COLUMNS, strict=False):
        price, change = dash[f"{col}4"].value, dash[f"{chr(ord(col) + 1)}4"].value
        assert f'GOOGLEFINANCE("{tick}","price")' in str(price), name
        assert f'GOOGLEFINANCE("{tick}","changepct")' in str(change), name


@pytest.mark.parametrize("lang", ["ko", "en"])
@pytest.mark.parametrize("base", EXPECTED)
def test_the_rate_follows_the_last_index_and_names_the_largest_foreign_currency(
    builds: Builds, lang: str, base: str
) -> None:
    ws = builds.read(lang, base=base)
    with language(lang):
        dash = ws[sheet_name(Sheet.DASHBOARD)]
        top = layout.TOP_FOREIGN.ref()
        base_cell = layout.BASE.ref()
    col = SLOT_COLUMNS[len(EXPECTED[base])]
    name, price, change = (str(dash[f"{c}{r}"].value) for c, r in
                           ((col, 3), (col, 4), (chr(ord(col) + 1), 4)))  # fmt: skip
    for formula in (name, price, change):
        assert top in formula
    assert f'"CURRENCY:"&fx_code&{base_cell}' in change
    assert "SPARKLINE" not in name + price + change


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_strip_has_no_chart_and_no_change_over_90_days(builds: Builds, lang: str) -> None:
    ws = builds.read(lang)
    with language(lang):
        dash = ws[sheet_name(Sheet.DASHBOARD)]
    cells = [str(c.value) for row in dash.iter_rows(min_row=3, max_row=4) for c in row]
    assert not [c for c in cells if "SPARKLINE" in c or "TODAY()-90" in c]
