"""The holdings calculation sheet ("보유 계산") equals the old builder's, blank and sample."""

from __future__ import annotations

from pathlib import Path

import pytest

from old_build import KINDS, built_digest, stored_digest
from owlfolio.sheet import layout
from owlfolio.sheet.context import new_build
from owlfolio.sheet.labels import Sheet, sheet_name
from owlfolio.sheet.layout import Hold
from owlfolio.sheet.refs import down
from owlfolio.sheet.sheets import holdings
from shared_builds import Builds

FIRST = layout.HOLDING_FIRST_ROW


def test_google_finance_is_asked_for_the_code_as_written() -> None:
    """#35: no exchange is added and no other one is tried."""
    ctx = new_build()
    holdings.build(ctx)
    assert ctx[Sheet.HOLDINGS][f"{Hold.QUOTE}5"].value == '=IF($A5="","",$A5)'


def _no_quote() -> str:
    ctx = new_build()
    holdings.build(ctx)
    return str(ctx[Sheet.HOLDINGS][f"{Hold.NO_QUOTE}{FIRST}"].value)


def test_no_quote_is_one_on_a_held_code_of_known_currency_valued_at_0() -> None:
    """#155 (decided 2026-12-10): the settings sheet's note (`cur<>""`, price 0) on a code
    held now; every other row is empty."""
    formula = _no_quote()
    code, qty, cur, price = (down(c, FIRST) for c in (Hold.CODE, Hold.QTY, Hold.CUR, Hold.PRICE))
    assert formula.startswith(f'=ARRAYFORMULA(IF({code}="",,')
    assert f'IF(({qty}>0)*({cur}<>"")*({price}=0)>0,1,"")' in formula


def test_no_quote_reaches_the_end_of_the_sheet_and_stops_at_no_fixed_row() -> None:
    """#155: one formula in its heading cell, as the other columns of the sheet are."""
    formula = _no_quote()
    assert "ROWS(" in formula
    assert str(layout.HOLDING_LAST_ROW) not in formula


def test_a_typed_price_is_not_a_missing_quote(builds: Builds) -> None:
    """#155 (decided 2026-12-10): a row valued at a typed price is told apart by column E,
    not by this name. The edge build types a price for two held codes; the price column
    takes a typed price first, so it is not 0 and the name is empty for them."""
    wb = builds.read("ko", edge=True)
    table = layout.TICKER_SETTINGS
    ws = wb[sheet_name(Sheet.SETTINGS)]
    typed = {
        str(ws[f"{table.first_col}{r}"].value): ws[f"{table.last_col}{r}"].value
        for r in range(table.first_row, table.last_row + 1)
    }
    for code in ("OWL:EUROFUND", "NASDAQ:OWLCO"):
        assert isinstance(typed[code], int | float)
        assert typed[code] > 0
    price = wb[sheet_name(Sheet.HOLDINGS)][f"{Hold.PRICE}{FIRST}"].value
    code, manual = down(Hold.CODE, FIRST), down(Hold.MANUAL, FIRST)
    assert str(price).startswith(f'=ARRAYFORMULA(IF({code}="",,IF({manual}<>"",{manual},')


@pytest.mark.parametrize("kind", KINDS)
def test_holdings_sheet_equals_the_old_build(kind: str, tmp_path: Path) -> None:
    built = built_digest(holdings.build, Sheet.HOLDINGS, kind, tmp_path)
    assert built == stored_digest(Sheet.HOLDINGS, kind)
