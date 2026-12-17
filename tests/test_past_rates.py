"""The hidden past-rates sheet (#50): one table of daily rates per foreign currency.

Google Sheets is not run here: these read the formulas as text.
"""

from __future__ import annotations

import re

import pytest
from openpyxl.worksheet.worksheet import Worksheet

from owlfolio.sheet import layout
from owlfolio.sheet.digest import cells
from owlfolio.sheet.labels import Sheet, sheet_name
from owlfolio.sheet.layout import Cur
from shared_builds import Builds

FIRST = layout.PAST_RATES.first_row
SLOTS = range(1, layout.CURRENCY_SLOTS)


@pytest.fixture(scope="module")
def past(builds: Builds) -> Worksheet:
    ws = builds.read("ko")[sheet_name(Sheet.PAST_RATES)]
    assert isinstance(ws, Worksheet)
    return ws


def _formula(ws: Worksheet, slot: int) -> str:
    value = ws[f"{layout.past_rate_cols(slot)[0]}{FIRST}"].value
    return str(getattr(value, "text", value))


def test_every_foreign_currency_slot_has_its_own_two_columns(past: Worksheet) -> None:
    """The currency sheet lists the base first, then up to eleven foreign currencies."""
    cols = [layout.past_rate_cols(slot) for slot in SLOTS]
    assert cols[0] == ("A", "B")
    assert cols[-1] == ("U", layout.PAST_RATES.last_col)
    for slot, (day, _) in zip(SLOTS, cols, strict=True):
        row = layout.CURRENCY_FIRST_ROW + slot
        code = layout.Cell(Sheet.CURRENCIES, Cur.CODE, row).ref()
        assert code in str(past[f"{day}{layout.PAST_RATE_CODE_ROW}"].value)
        assert f"${day}${layout.PAST_RATE_CODE_ROW}" in _formula(past, slot)


def test_the_history_starts_ahead_of_the_first_trade_and_ends_today(past: Worksheet) -> None:
    """Ten days ahead, so that a first trade on a holiday has a rate before it; never more
    days than the rows below the heading, which the history would not fit."""
    formula = _formula(past, 1)
    start = f"MAX(d-{layout.PAST_RATE_LEAD},TODAY()-{layout.PAST_RATES.rows - 1})"
    assert f"LET(c,$A$3,d,{layout.FIRST_DAY.ref()}," in formula
    assert formula.count("GOOGLEFINANCE(") == 3
    assert formula.count(',"price",s,TODAY())') == 3
    assert f"s,{start}" in formula


def test_the_direct_pair_comes_first_and_the_dollar_is_the_fallback(past: Worksheet) -> None:
    formula, base = _formula(past, 1), layout.BASE.ref()
    direct, bridged, rest = (
        f'"CURRENCY:"&c&{base}',
        '"CURRENCY:"&c&"USD"',
        f'"CURRENCY:"&"USD"&{base}',
    )
    assert formula.index(direct) < formula.index(bridged) < formula.index(rest)
    # Only a pair with no rate at all goes through the dollar, and not the dollar itself.
    assert "IF(COUNT(h)>0,h," in formula
    assert f'IF(OR(c="USD",{base}="USD"),""' in formula


def test_rates_are_matched_by_whole_day(past: Worksheet) -> None:
    """Google's days carry a time of day, and the two pairs can miss different days."""
    formula = _formula(past, 1)
    assert formula.count("INT(INDEX(g,,1))") == 3
    assert "VLOOKUP(a,y,2,TRUE)" in formula


def test_the_sheet_has_the_rows_a_long_history_fills(past: Worksheet) -> None:
    """Google Sheets makes as many rows as the file uses, and refuses a result that runs
    past them: a mark on the last one makes room for more than twenty years."""
    assert layout.PAST_RATES.rows >= 20 * 366
    assert past.max_row == layout.PAST_RATES.last_row + 1


def test_the_sheet_is_hidden_and_the_only_one_with_a_rate_history(builds: Builds) -> None:
    wb = builds.read("ko")
    assert wb[sheet_name(Sheet.PAST_RATES)].sheet_state == "hidden"
    daily = re.compile(r'"CURRENCY:".{0,60}"price",s,TODAY\(\)')
    having = {
        ws.title
        for ws in wb.worksheets
        for c in cells(ws)
        if daily.search(str(getattr(c.value, "text", c.value)))
    }
    # The weekly benchmark (#495) asks for the index's currency, which need not be one held.
    assert having == {sheet_name(Sheet.PAST_RATES), sheet_name(Sheet.WEEKLY_BENCH)}
