"""A code's currency is guessed only where near certain; a row whose currency stays
unknown is left out of every total and named (#38).

Seams: `money.guess`, `reference.calculate`, and the built workbook saved and read back
(formula text). What Google Finance answers for a code, and the values the formulas
give, are seen in Google Sheets only.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import date

import pytest
from openpyxl import Workbook

from owlfolio.money import GUESSES, MINOR_UNITS, guess
from owlfolio.reference import calculate
from owlfolio.sheet import layout
from owlfolio.sheet.labels import INPUT, SHORT, Sheet, language, sheet_name
from owlfolio.sheet.layout import Check, Found, Hold, Tx
from owlfolio.trades import Kind, Trade
from shared_builds import Builds


@pytest.mark.parametrize(
    ("code", "currency"),
    [
        ("KRX:005930", "KRW"), ("KOSDAQ:035720", "KRW"), ("TYO:7203", "JPY"),
        ("NYSE:KO", "USD"), ("NASDAQ:NVDA", "USD"), ("NYSEARCA:SPY", "USD"),
        ("NYSEAMERICAN:SIM", "USD"), ("AAPL", "USD"), ("BRK.B", "USD"), ("BF-B", "USD"),
        ("005930", None), ("TSE:RY", None), ("LON:VOD", None), ("OWL:EUROFUND", None),
        ("KODEX 200", None), ("7203.T", None), ("GOOGLEX", None),
    ],
)  # fmt: skip
def test_only_a_near_certain_code_is_guessed(code: str, currency: str | None) -> None:
    assert guess(code) == currency


def test_the_model_leaves_out_every_row_whose_currency_is_unknown() -> None:
    day = date(2026, 1, 5)
    known = [Trade(day, "a", Kind.DEPOSIT, None, "KRW", None, 1000)]
    unknown = [
        Trade(day, "a", Kind.BUY, "LON:VOD", None, 2, 100),
        Trade(day, "a", Kind.DIVIDEND, "LON:VOD", None, None, 5),
        Trade(day, "a", Kind.FX_BUY, None, None, 10, 1400),
    ]
    alone, mixed = calculate(known), calculate(known + unknown)
    assert mixed.totals == alone.totals
    assert mixed.positions == alone.positions == {}
    assert mixed.cash == alone.cash
    pounds = Trade(day, "a", Kind.FX_BUY, "GBP", "KRW", 200, 340000)  # valued from these (#47)
    written = calculate([*known, pounds, Trade(day, "a", Kind.BUY, "LON:VOD", "GBP", 2, 100)])
    assert list(written.positions) == ["LON:VOD"]


def _merged(new: str, old: str = "OWL:A", old_cur: str | None = "USD") -> list[Trade]:
    """2,000 dollars bought for 2,600,000 won, 10 of `old` bought for 1,000 of them, merged
    into 10 of `new` (#75)."""
    return [
        Trade(date(2026, 1, 5), "a", Kind.DEPOSIT, None, "KRW", None, 2600000),
        Trade(date(2026, 1, 6), "a", Kind.FX_BUY, "USD", "KRW", 2000, 2600000),
        Trade(date(2026, 1, 7), "a", Kind.BUY, old, old_cur, 10, 1000),
        Trade(date(2026, 1, 8), "a", Kind.MERGER, new, old, 10, 10),
    ]


def _sale(code: str, currency: str | None = None) -> Trade:
    return Trade(date(2026, 1, 9), "a", Kind.SELL, code, currency, 10, 1500)


@pytest.mark.parametrize("kind", [Kind.MERGER, Kind.SPIN_OFF, Kind.DEMERGER])
def test_a_new_stock_with_no_currency_takes_the_old_stocks(kind: Kind) -> None:
    *before, merger = _merged("OWL:B")
    action = replace(merger, kind=kind, amount=10 if kind is Kind.MERGER else 0.5)
    out = calculate([*before, action, _sale("OWL:B")])
    assert out.cash["USD"] == 2500
    assert out.positions["OWL:B"].quantity == 0
    if kind is Kind.MERGER:
        assert out.totals.realized == 650000  # (1,500 - 1,000) at the 1,300 held


@pytest.mark.parametrize(
    ("rows", "cash"),
    [
        # a code that can be guessed keeps its guess, not the old stock's currency
        ([*_merged("TYO:7203"), Trade(date(2026, 1, 5), "a", Kind.FX_BUY, "JPY", "KRW", 100, 900),
          _sale("TYO:7203")], {"USD": 1000, "JPY": 1600, "KRW": -900}),
        # a currency written on one of the new stock's rows wins
        ([*_merged("OWL:B"), _sale("OWL:B", "KRW")], {"USD": 1000, "KRW": 1500}),
        # an old stock with no currency gives none: the sale is left out
        ([*_merged("OWL:B", old_cur=None), _sale("OWL:B")], {"USD": 2000}),
        # one step only: OWL:B took its currency, so it gives OWL:C none
        ([*_merged("OWL:B"), Trade(date(2026, 1, 8), "a", Kind.MERGER, "OWL:C", "OWL:B", 10, 10),
          _sale("OWL:C")], {"USD": 1000}),
        # an exchange's code is a currency, not an old stock, though it reads like a US ticker
        ([*_merged("OWL:A")[:2], Trade(date(2026, 1, 8), "a", Kind.MERGER, "OWL:B", "USD", 10, 10),
          _sale("OWL:B")], {"USD": 2000}),
    ],
)  # fmt: skip
def test_the_old_stocks_currency_is_the_last_resort(
    rows: list[Trade], cash: dict[str, float]
) -> None:
    out = calculate(rows)
    assert {cur: units for cur, units in out.cash.items() if units} == cash


@dataclass
class Built:
    wb: Workbook
    lang: str

    def cell(self, which: Sheet, at: str) -> str:
        with language(self.lang):
            return str(self.wb[sheet_name(which)][at].value)

    def word(self, table: Mapping[str, str], key: str) -> str:
        with language(self.lang):
            return table[key]


@pytest.fixture(scope="module", params=["ko", "en"])
def built(request: pytest.FixtureRequest, builds: Builds) -> Built:
    return Built(builds.read(request.param), request.param)


def test_the_holding_currency_falls_back_to_the_guesses_in_order(built: Built) -> None:
    formula = built.cell(Sheet.HOLDINGS, f"{Hold.CUR_OWN}5")
    at = [formula.index(f'"{pattern}"),"{cur}"') for pattern, cur in GUESSES]
    assert at == sorted(at)
    assert f'"{GUESSES[-1][1]}",""))' in formula  # after the last guess: no currency


def test_a_minor_unit_google_answers_becomes_its_major_currency_exactly(built: Built) -> None:
    """#93: each unit read in Google Sheets (2026-12-09) maps to its currency by an exact,
    case-sensitive match, and any other answer stays what it is."""
    assert [m[:2] for m in MINOR_UNITS] == [("GBX", "GBP"), ("ZAC", "ZAR"), ("ILA", "ILS")]
    formula = built.cell(Sheet.HOLDINGS, f"{Hold.CUR_OWN}5")
    col = Hold.GF_CUR
    google = f"${col}$5:INDEX(${col}:${col},ROWS(${col}:${col}))"
    chain = "".join(f'IF(EXACT({google},"{minor}"),"{major}",' for minor, major, _ in MINOR_UNITS)
    assert f'IF({google}<>"",{chain}{google}{")" * len(MINOR_UNITS)},' in formula


def test_a_minor_units_price_and_52_week_range_are_divided_by_its_count(built: Built) -> None:
    """#93: by what Google says the code's currency is, so a row that writes `GBP` is valued
    in pounds too; a unit not in the table divides by 1. The day's change is a ratio of two
    prices in one unit, so it is not divided."""
    unit = f"${Hold.GF_CUR}5"
    chain = "".join(f'IF(EXACT({unit},"{m}"),{count},' for m, _, count in MINOR_UNITS)
    divisor = f"/{chain}1{')' * len(MINOR_UNITS)}"
    for col, attr in ((Hold.LIVE, "price"), (Hold.LOW52, "low52"), (Hold.HIGH52, "high52")):
        formula = built.cell(Sheet.HOLDINGS, f"{col}5")
        assert f'GOOGLEFINANCE(${Hold.QUOTE}5,"{attr}"){divisor}' in formula, col
    change = built.cell(Sheet.HOLDINGS, f"{Hold.CHANGE}5")
    assert f'GOOGLEFINANCE(${Hold.QUOTE}5,"changepct")/100' in change


def test_the_holding_currency_ends_at_the_old_stocks_own(built: Built) -> None:
    """The old stock is the one the code's lowest corporate row names; its own currency is
    read, which holds no inherited one, so nothing refers to itself (#75)."""
    formula = built.cell(Sheet.HOLDINGS, "C5")
    own = f"${Hold.CUR_OWN}$5:INDEX("
    with language(built.lang):
        old = f"CHOOSEROWS(FILTER({layout.trades(Tx.CODE2)},{layout.trades(Tx.CODE)}=t,"
    assert 'IF(o<>"",o,' in formula
    assert f"IFERROR(INDEX({own}" in formula
    assert old in formula
    assert "$C$5" not in formula


def test_a_row_whose_currency_is_unknown_has_no_type_in_the_calculation(built: Built) -> None:
    # Left out: "", else the typed type's code (an exchange between two foreign currencies
    # takes its own, #49).
    assert ',"",IF(' in built.cell(Sheet.TRADES, "C5")
    assert ',"fx_between",kc)))' in built.cell(Sheet.TRADES, "C5")
    assert '"USD"' not in built.cell(Sheet.TRADES, "L5")  # an exchange no longer defaults


@pytest.mark.parametrize(
    ("which", "at", "table", "key"),
    [
        (Sheet.INPUT, f"{Check.MESSAGE}4", INPUT, "need_currency"),
        (Sheet.INPUT, f"{Check.MESSAGE}4", INPUT, "fx_currency"),
        (Sheet.SETTINGS, f"{Found.CHECK}4", INPUT, "need_currency"),
        (Sheet.SETTINGS, f"{Found.CHECK}4", INPUT, "guessed"),
        # The dashboard's last kind of warning has a cell of its own (#300).
        (Sheet.LISTS, "B35", SHORT, "unknown"), (Sheet.HOLDINGS_VIEW, "B4", SHORT, "unknown"),
    ],
)  # fmt: skip
def test_the_rows_codes_and_alert_lines_ask_for_the_currency(
    built: Built, which: Sheet, at: str, table: Mapping[str, str], key: str
) -> None:
    assert built.word(table, key) in built.cell(which, at)


@pytest.mark.parametrize("which", [Sheet.DASHBOARD, Sheet.HOLDINGS_VIEW])
def test_the_alert_lines_count_and_name_the_codes_the_settings_sheet_marks(
    built: Built, which: Sheet
) -> None:
    """The dashboard's and the holdings view's alert line count and name the codes that the
    settings sheet's list of codes found marks as needing a currency, from that list
    (K5:L204 since #121). Until this fix they read the input sheet's K:L, To account and
    Note, so the line never named a code."""
    at = {Sheet.DASHBOARD: "B2", Sheet.HOLDINGS_VIEW: "B4"}[which]
    if which is Sheet.DASHBOARD:  # its kinds of warning have cells of their own (#300)
        which, at = Sheet.LISTS, "B35"
    with language(built.lang):
        on = f"'{sheet_name(Sheet.SETTINGS)}'!"
        needs = f'"{INPUT["need_currency"]}"'
    area = layout.TICKERS_FOUND
    codes, checks = (f"{on}${c}${area.first_row}:${c}${area.last_row}"
                     for c in (Found.CODE, Found.CHECK))  # fmt: skip
    line = built.cell(which, at)
    assert f"COUNTIF({checks},{needs})" in line
    assert f"FILTER({codes},{checks}={needs})" in line
