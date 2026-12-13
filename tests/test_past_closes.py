"""The hidden past-closes sheet (#50): the daily closes of a hundred codes held in the history.

Google Sheets is not run here: these read the formulas as text.
"""

from __future__ import annotations

import pytest
from openpyxl.worksheet.worksheet import Worksheet

from owlfolio.money import MINOR_UNITS
from owlfolio.sheet import layout
from owlfolio.sheet.labels import Sheet, sheet_name
from owlfolio.sheet.layout import Hold, Tx
from shared_builds import Builds

FIRST = layout.PAST_CLOSES.first_row


@pytest.fixture(scope="module")
def past(builds: Builds) -> Worksheet:
    ws = builds.read("ko")[sheet_name(Sheet.PAST_CLOSES)]
    assert isinstance(ws, Worksheet)
    return ws


def _formula(ws: Worksheet, cell: str) -> str:
    value = ws[cell].value
    return str(getattr(value, "text", value))


def test_a_hundred_slots_take_the_codes_from_the_top_of_the_list(past: Worksheet) -> None:
    assert layout.CLOSE_SLOTS == 100  # decided 2026-12-08
    for slot in range(1, layout.CLOSE_SLOTS + 1):
        day, close = layout.past_close_cols(slot)
        assert past[f"{day}3"].value == f'=$A${FIRST + slot - 1}&""'
        formula = _formula(past, f"{day}{FIRST}")
        assert f"LET(c,${day}$3," in formula
        assert f"/${close}$3" in formula
    assert layout.past_close_cols(1) == ("B", "C")
    assert close == layout.PAST_CLOSES.last_col


def test_the_history_goes_back_to_the_first_trade_and_five_years_at_most(past: Worksheet) -> None:
    first = layout.FIRST_DAY.ref()
    start = past[layout.HISTORY_START.a1].value
    assert start == f'=IF(N({first})=0,"",MAX({first},EDATE(TODAY(),-60)))'


def test_the_list_puts_the_codes_held_now_first(past: Worksheet) -> None:
    """Past a hundred, the codes held now take the slots first (decided 2026-12-13); among
    them, and among the sold, the holdings sheet's order stays."""
    formula = _formula(past, f"A{FIRST}")
    row = layout.holdings(Hold.ROW)
    assert f"SORT(FILTER(t,keep),FILTER(held,keep),FALSE,FILTER({row},keep),TRUE)" in formula
    assert f"held,IF(ABS({layout.holdings(Hold.QTY)})>0.000000001,1,0)" in formula
    assert f'({layout.holdings(Hold.CUR)}<>"")' in formula  # an unknown currency counts nowhere


def test_a_sold_out_code_is_listed_when_it_was_held_in_the_history(past: Worksheet) -> None:
    """Its last row is later than the history's first day and than its own first row; a
    corporate action that took it as the old code is its last row too."""
    formula = _formula(past, f"A{FIRST}")
    day, code, old = (layout.trades(c) for c in (Tx.DAY, Tx.CODE, Tx.CODE2))
    last = f"MAX(MAXIFS({day},{code},x),MAXIFS({day},{old},x))"
    assert f"IF({last}>MAX($A$3,MINIFS({day},{code},x)),1,0)" in formula


def test_a_codes_closes_start_ahead_of_its_first_day_in_the_history(past: Worksheet) -> None:
    formula = _formula(past, f"B{FIRST}")
    first = f"MINIFS({layout.trades(Tx.DAY)},{layout.trades(Tx.CODE)},c)"
    assert f"LET(s,MAX($A$3,{first})-{layout.PAST_RATE_LEAD}," in formula
    assert 'GOOGLEFINANCE(c,"price",s,TODAY())' in formula
    assert "INT(INDEX(g,,1))" in formula  # Google's days carry a time of day


def test_a_minor_units_closes_are_divided_by_its_count(past: Worksheet) -> None:
    """#93: pence become pounds by what Google says the code's currency is."""
    chain = "".join(f'IF(EXACT(u,"{unit}"),{count},' for unit, _, count in MINOR_UNITS)
    divisor = f"{chain}1{')' * len(MINOR_UNITS)}"
    assert past["C3"].value == (
        f'=IF($B$3="","",LET(u,IFERROR(GOOGLEFINANCE($B$3,"currency"),""),{divisor}))'
    )


def test_the_sheet_is_hidden_and_has_the_rows_the_history_fills(past: Worksheet) -> None:
    """Five years and the days ahead of them, both ends counted: a result that runs past
    the sheet's last row is refused whole."""
    assert past.sheet_state == "hidden"
    assert layout.PAST_CLOSES.rows >= 5 * 365 + 2 + layout.PAST_RATE_LEAD + 1
    assert past.max_row == layout.PAST_CLOSES.last_row + 1
