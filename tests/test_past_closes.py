"""The hidden past-closes sheet (#50): the daily closes of a hundred codes held in the history.

Google Sheets is not run here: these read the formulas as text.
"""

from __future__ import annotations

import pytest
from openpyxl.worksheet.worksheet import Worksheet

from owlfolio.money import MINOR_UNITS
from owlfolio.sheet import layout
from owlfolio.sheet.labels import Sheet, sheet_name
from owlfolio.sheet.layout import Hold, Set, Tx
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
        assert f"LET(c,${day}$3,s,$B${FIRST + slot - 1}," in formula
        assert f"/${close}$3" in formula
    assert layout.past_close_cols(1) == ("C", "D")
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
    """Its shares last changed later than the history's first day and than they first did; a
    corporate action that took it as the old code changes them too. A dividend after it was
    sold, or a row the totals leave out, changes none and does not list it."""
    formula = _formula(past, f"A{FIRST}")
    day, code, change = (layout.trades(c) for c in (Tx.DAY, Tx.CODE, Tx.QTY_CHANGE))
    old, taken = layout.trades(Tx.CODE2), layout.trades(Tx.CHANGE2)
    last = f'MAX(MAXIFS({day},{code},x,{change},"<>0"),MAXIFS({day},{old},x,{taken},"<>0"))'
    first = f'MINIFS({day},{code},x,{change},"<>0")'
    assert f"IF({last}>MAX($A$3,{first}),1,0)" in formula


def test_a_codes_closes_start_ahead_of_its_first_day_in_the_history(past: Worksheet) -> None:
    day, code, change = (layout.trades(c) for c in (Tx.DAY, Tx.CODE, Tx.QTY_CHANGE))
    first = f'MINIFS({day},{code},x,{change},"<>0")'
    assert _formula(past, f"B{FIRST}") == (
        f'=ARRAYFORMULA(MAP($A$5:$A$104,LAMBDA(x,IF(x="","",MAX($A$3,{first})-10))))'
    )
    closes = _formula(past, f"C{FIRST}")
    assert 'GOOGLEFINANCE(c,"price",s,TODAY())' in closes
    assert "INT(INDEX(g,,1))" in closes  # Google's days carry a time of day
    assert "!" not in closes  # an edited trade need not ask Google for every close again


def test_the_warning_names_the_codes_past_the_slots_counted_at_cost(builds: Builds) -> None:
    """Those held at the end of a day before their typed price counts: not one bought and sold
    within a day, nor one whose price counts from its first day in the history on."""
    line = str(builds.read("ko")[sheet_name(Sheet.LISTS)]["B36"].value)
    past = "'지난 시세'!$A$105:$A$1845"
    assert line.startswith(f'=IF(COUNTIF({past},"?*")=0,"",LET(c,FILTER({past},{past}<>""),')
    day, code, change = (layout.trades(c) for c in (Tx.DAY, Tx.CODE, Tx.QTY_CHANGE))
    assert "s,'지난 시세'!$A$3,w," in line
    assert f"IFERROR(N(INDEX({layout.settings(Set.PRICE_DATE)},INDEX(" in line
    assert "z,IF(w>0,MIN(w,TODAY()+1),TODAY()+1)," in line
    assert "MAX(MAP(d,LAMBDA(e,IF(e<z,IF(ABS(" in line
    assert f'SUMIFS({change},{code},x,{day},"<"&(INT(e)+1))' in line
    assert "CHOOSEROWS(FILTER(c,k=1),SEQUENCE(MIN(3,n)))" in line
    assert '&IF(n>3," 외 "&(n-3)&"개","")&".  "' in line


def test_a_minor_units_closes_are_divided_by_its_count(past: Worksheet) -> None:
    """#93: pence become pounds by what Google says the code's currency is."""
    chain = "".join(f'IF(EXACT(u,"{unit}"),{count},' for unit, _, count in MINOR_UNITS)
    divisor = f"{chain}1{')' * len(MINOR_UNITS)}"
    assert past["D3"].value == (
        f'=IF($C$3="","",LET(u,IFERROR(GOOGLEFINANCE($C$3,"currency"),""),{divisor}))'
    )


def test_the_sheet_is_hidden_and_has_the_rows_the_history_fills(past: Worksheet) -> None:
    """Five years and the days ahead of them, both ends counted: a result that runs past
    the sheet's last row is refused whole."""
    assert past.sheet_state == "hidden"
    assert layout.PAST_CLOSES.rows >= 5 * 365 + 2 + layout.PAST_RATE_LEAD + 1
    assert past.max_row == layout.PAST_CLOSES.last_row + 1
