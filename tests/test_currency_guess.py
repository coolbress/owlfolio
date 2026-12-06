"""A code's currency is guessed only where near certain; a row whose currency stays
unknown is left out of every total and named (#38).

Seams: `money.guess`, `reference.calculate`, and the built workbook saved and read back
(formula text). What Google Finance answers for a code, and the values the formulas
give, are seen in Google Sheets only.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date

import pytest
from openpyxl import Workbook

from owlfolio.money import GUESSES, guess
from owlfolio.reference import calculate
from owlfolio.sheet import layout
from owlfolio.sheet.labels import INPUT, SHORT, Sheet, language, sheet_name
from owlfolio.sheet.layout import Check, Found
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
    formula = built.cell(Sheet.HOLDINGS, "C5")
    at = [formula.index(f'"{pattern}"),"{cur}"') for pattern, cur in GUESSES]
    assert at == sorted(at)
    assert f'"{GUESSES[-1][1]}",""))' in formula  # after the last guess: no currency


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
        (Sheet.DASHBOARD, "B2", SHORT, "unknown"), (Sheet.HOLDINGS_VIEW, "B6", SHORT, "unknown"),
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
    at = {Sheet.DASHBOARD: "B2", Sheet.HOLDINGS_VIEW: "B6"}[which]
    with language(built.lang):
        on = f"'{sheet_name(Sheet.SETTINGS)}'!"
        needs = f'"{INPUT["need_currency"]}"'
    area = layout.TICKERS_FOUND
    codes, checks = (f"{on}${c}${area.first_row}:${c}${area.last_row}"
                     for c in (Found.CODE, Found.CHECK))  # fmt: skip
    line = built.cell(which, at)
    assert f"COUNTIF({checks},{needs})" in line
    assert f"FILTER({codes},{checks}={needs})" in line
