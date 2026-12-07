"""The corporate actions' quantities in the workbook, before the types are offered (#75, piece D,
second part). Google Sheets is not run: the tests read the built formulas."""

from __future__ import annotations

from owlfolio.reference import DUST, HOLDINGS_ORDER
from owlfolio.sheet import layout
from owlfolio.sheet.context import new_build
from owlfolio.sheet.labels import Sheet
from owlfolio.sheet.layout import Hold, In, Tx
from owlfolio.sheet.refs import normal_code
from owlfolio.sheet.sheets import holdings, holdings_view, trades
from owlfolio.trades import CORPORATE_KINDS, SHEET_KINDS


def built(col: str) -> str:
    ctx = new_build()
    trades.build(ctx)
    return str(ctx[Sheet.TRADES][f"{col}{trades.FIRST}"].value)


def test_the_types_are_not_offered_yet_so_no_figure_changes() -> None:
    assert not CORPORATE_KINDS & set(SHEET_KINDS)


def test_the_old_code_is_pulled_from_the_currency_cell_of_a_corporate_action_only() -> None:
    old = built(Tx.CODE2)
    assert f'{normal_code(trades.src(In.CUR))},""))' in old
    for kind in trades.CORPORATE:
        assert f'(kc="{kind.value}")' in old
    # Its currency cell writes no currency, and no unknown currency leaves the row out.
    assert 'IF(((kc="merger")' in built(Tx.CUR_IN)
    assert '(1-((kc="merger")' in built(Tx.KIND)


def test_the_actions_are_worked_out_one_by_one_from_trades_and_transfers() -> None:
    formula = built(Tx.CORP_GONE)
    assert 'res,REDUCE(IF(SEQUENCE(ROWS(o))>0,""),SEQUENCE(ROWS(o)),' in formula
    # In the holdings order, reading only what does not read this column.
    assert f"o,SORT(FILTER({trades.c(Tx.HOLD_ORDER)},co)," in formula
    assert f"SUMIFS({trades.c(Tx.TRADE_QTY)}," in formula
    for col in (Tx.QTY_CHANGE, Tx.CHANGE2, Tx.HELD):
        assert trades.c(col) not in formula
    # What earlier actions gave and took counts, so one may follow another.
    assert "m,INDEX(ba,j)+SUM((nw=x)*(ac=a)*gi)-SUM((ox=x)*(ac=a)*go)," in formula
    # A merger gives up at most what is held; a demerger a share; a spin-off nothing.
    assert 'w,IF(t="merger",IF(v<m,v,m),IF(t="demerger",p*m,0)),' in formula
    # Dust is none, as in the reference, and the shares given up are kept as they are.
    assert f"ok,(m>={DUST})*(h>={DUST})*" in formula
    assert f"y,IF(h-w<{DUST},h,w)," in formula
    assert 'IF(ok>0,y,""),g)' in formula
    assert "p,IF(v>1,v/100,v)," in formula
    # An error in the working shows as one: it is not read as no corporate action.
    assert "IFERROR(" not in formula


def test_the_new_shares_join_the_codes_change_and_the_old_ones_leave_theirs() -> None:
    gone, qty, trade = (trades.c(x) for x in (Tx.CORP_GONE, Tx.QTY, Tx.TRADE_QTY))
    # Chosen, not added, so a quantity typed as text is no error.
    assert built(Tx.QTY_CHANGE).endswith(f"(IF(ISNUMBER({gone}),{qty},{trade}))")
    assert f"IF(ISNUMBER({gone}),-{gone},0)" in built(Tx.CHANGE2)
    old, change = trades.c(Tx.CODE2), trades.c(Tx.CHANGE2)
    for col in (Tx.HELD, Tx.MOVED_SHORT, Tx.SAME_DAY):
        assert f"SUMIFS({change}," in built(col)
        assert old in built(col)


def test_the_holdings_and_the_line_by_account_count_what_was_taken() -> None:
    ctx = new_build()
    holdings.build(ctx)
    qty = str(ctx[Sheet.HOLDINGS][f"{Hold.QTY}{layout.HOLDING_FIRST_ROW}"].value)
    assert f",{layout.trades(Tx.CHANGE2)})" in qty
    ctx = new_build()
    holdings_view.build(ctx)
    line = str(ctx[Sheet.HOLDINGS_VIEW][f"O{layout.HV_HELD.first_row}"].value)
    assert f"+SUMIFS({layout.trades(Tx.CHANGE2)},{layout.trades(Tx.CODE2)}," in line


def test_the_three_actions_share_one_place_in_a_day() -> None:
    key = trades.order_key(HOLDINGS_ORDER)
    places = {kind.value: f'*(kc="{kind.value}")' for kind in trades.CORPORATE}
    first = HOLDINGS_ORDER.index(trades.CORPORATE[0])
    for word in places.values():
        assert f"{first}{word}" in key
