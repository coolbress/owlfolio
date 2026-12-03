"""The trades calculation sheet ("거래 계산"): its stored digest and its order key."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from old_build import KINDS, built_digest, stored_digest
from owlfolio.sheet.context import new_build
from owlfolio.sheet.labels import Sheet
from owlfolio.sheet.layout import Tx
from owlfolio.sheet.refs import down
from owlfolio.sheet.sheets import trades


@pytest.mark.parametrize("kind", KINDS)
def test_trades_sheet_equals_its_stored_digest(kind: str, tmp_path: Path) -> None:
    built = built_digest(trades.build, Sheet.TRADES, kind, tmp_path)
    assert built == stored_digest(Sheet.TRADES, kind)


def _formulas() -> dict[str, str]:
    ctx = new_build(sample=False)
    trades.build(ctx)
    ws = ctx[Sheet.TRADES]
    return {
        c.coordinate: c.value
        for row in ws.iter_rows()
        for c in row
        if isinstance(c.value, str) and c.value.startswith("=")
    }


ORDER = down(Tx.ORDER, trades.FIRST)


def test_the_order_key_is_the_date_then_the_row() -> None:
    day = down(Tx.DAY, trades.FIRST)
    key = _formulas()[f"{Tx.ORDER}{trades.FIRST}"]
    assert key == f'=ARRAYFORMULA(IF({day}="",,INT({day})*100000+ROW({day})))'


def test_the_rate_today_flag_is_the_rates_last_branch_where_money_moves() -> None:
    """#47: the rate is the exchange's own, else the average held, else today's; the flag
    the input sheet notes in grey is 1 on that last branch, for a row that moves money."""
    f = _formulas()
    before, net = (down(c, trades.FIRST) for c in (Tx.FX_BEFORE, Tx.NET))
    rate, flag = f[f"{Tx.RATE}{trades.FIRST}"], f[f"{Tx.AT_TODAY}{trades.FIRST}"]
    assert f"IF({before}>0," in rate
    assert "(1-((" in flag
    assert '="fx_buy")+(' in flag
    assert flag.endswith(f"*({before}<=0)*({net}<>0)>0,1,0)))")


def test_every_earlier_or_later_test_compares_the_order_key() -> None:
    """A criterion `"<"&r` or `"<="&r` decides what came first; its range is the key."""
    found = 0
    for cell, formula in _formulas().items():
        for match in re.finditer(r',"<=?"&', formula):
            found += 1
            assert formula[: match.start()].endswith(ORDER), cell
    assert found >= 10  # every running sum: quantities, costs, epochs, foreign cash
