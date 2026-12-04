"""The trades calculation sheet ("거래 계산"): its stored digest and its order key."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from old_build import KINDS, built_digest, stored_digest
from owlfolio.reference import DUST
from owlfolio.sheet import layout
from owlfolio.sheet.context import new_build
from owlfolio.sheet.labels import Sheet, sheet_name
from owlfolio.sheet.layout import Check, Found, Hold, Tx
from owlfolio.sheet.refs import down
from owlfolio.sheet.sheets import inputs, trades
from shared_builds import Builds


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


def test_a_row_of_an_unknown_type_hands_on_no_code() -> None:
    """#107: `외화사기` or `매 수` with `USD` or `KRX:005930` in Code gives no code, as it
    gives no type; an exchange gives none either. A row left out for its unknown currency
    (#38) keeps its code: the rule is on the typed type `kc`, not on the type column."""
    code = _formulas()[f"{Tx.CODE}{trades.FIRST}"]
    assert code.endswith(',IF((((kc="fx_buy")+(kc="fx_sell")>0))+(kc="")>0,"",cd)),))')
    assert down(Tx.KIND, trades.FIRST) not in code


def test_every_list_of_codes_reads_the_trade_codes_alone(builds: Builds) -> None:
    """#107: the holdings' codes, the input sheet's codes found and a row's name all come
    from the trade calculation's code, so a code it does not hand on is in none of them."""
    wb = builds.read("ko", sample=True)
    d = layout.column(Sheet.TRADES, Tx.CODE, trades.FIRST)
    first, last = layout.HOLDING_FIRST_ROW, layout.HOLDING_LAST_ROW
    held = f"'{sheet_name(Sheet.HOLDINGS)}'!${Hold.CODE}${first}:${Hold.CODE}${last}"
    codes = wb[sheet_name(Sheet.HOLDINGS)][f"{Hold.CODE}{first}"].value
    assert codes == f'=IFERROR(UNIQUE(FILTER({d},{d}<>"")),)'
    found = str(wb[sheet_name(Sheet.INPUT)][f"{Found.CODE}{inputs.FIRST - 1}"].value)
    assert f'ARRAYFORMULA(IF({held}="",,{held}))' in found
    name = str(wb[sheet_name(Sheet.INPUT)][f"{Check.NAME}{inputs.FIRST - 1}"].value)
    assert f'ARRAYFORMULA(IF({d}="",,' in name


def test_no_column_takes_a_max_or_a_min_of_a_whole_column() -> None:
    """Inside an array formula MAX and MIN take one value for the whole column, not one per
    row: the money beyond a pool was every row's same number once (#47's review)."""
    found = {cell: f for cell, f in _formulas().items() if re.search(r"\b(MAX|MIN)\(", f)}
    assert found == {}


def test_a_foreign_balance_is_not_rounded_by_round_but_snapped_to_zero() -> None:
    """Google Sheets' ROUND(1300000, 8) gives 1300000.00000001 (read in its formula bar,
    #109), so 2,000,000 won sold with 1,300,000 held in a USD base left 699,999.99999999
    beyond the pool. A balance keeps its sum and is zero only when it is within `DUST`
    of zero. Python cannot reproduce Google's ROUND, so the formula itself is checked."""
    f = _formulas()
    for col in (Tx.FX_BEFORE, Tx.FX_AFTER):
        balance = f[f"{col}{trades.FIRST}"]
        assert "ROUND(" not in balance, col
        assert f"<{DUST},0," in balance, col


def test_every_earlier_or_later_test_compares_the_order_key() -> None:
    """A criterion `"<"&r` or `"<="&r` decides what came first; its range is the key."""
    found = 0
    for cell, formula in _formulas().items():
        for match in re.finditer(r',"<=?"&', formula):
            found += 1
            assert formula[: match.start()].endswith(ORDER), cell
    assert found >= 10  # every running sum: quantities, costs, epochs, foreign cash
