"""What a transfer moves between two accounts, before the type is offered (#75, piece C3, second
part): the moved columns, the account list, the performance sheet's accounts and the holdings
view's line. Google Sheets is not run: the tests read the built formulas."""

from __future__ import annotations

from owlfolio.sheet import layout
from owlfolio.sheet.context import new_build
from owlfolio.sheet.labels import Sheet
from owlfolio.sheet.layout import Tx
from owlfolio.sheet.sheets import holdings_view, lists, performance, trades
from owlfolio.trades import SHEET_KINDS, Kind

TO, ACCOUNT = layout.trades(Tx.MOVED_TO), layout.trades(Tx.ACCOUNT)
MOVED, SHARES = layout.trades(Tx.MOVED_KRW), layout.trades(Tx.MOVED_QTY)


def test_the_type_is_not_offered_yet_so_no_figure_changes() -> None:
    assert Kind.TRANSFER not in SHEET_KINDS


def test_only_a_transfer_to_another_account_moves_anything() -> None:
    ctx = new_build()
    trades.build(ctx)
    ws = ctx[Sheet.TRADES]
    to, account = trades.c(Tx.TO_ACCOUNT), trades.c(Tx.ACCOUNT)
    for col in (Tx.MOVED_QTY, Tx.MOVED_KRW, Tx.MOVED_TO):
        formula = str(ws[f"{col}{trades.FIRST}"].value)
        assert f'="{Kind.TRANSFER.value}")' in formula
        # Both accounts are named, and compared as text: a number is the same name.
        assert f'*({account}<>"")*({to}<>"")*({to}&""<>{account}&"")>0)' in formula
    # Shares move at the code's average cost, money at its worth in the base.
    moved = str(ws[f"{Tx.MOVED_KRW}{trades.FIRST}"].value)
    held = trades.c(Tx.HELD)
    average = f"{trades.c(Tx.QTY)}*{trades.c(Tx.COST_KRW)}/{held}"
    assert f"IF({held}>0,{average},0),{trades.c(Tx.NET_KRW)})" in moved


def test_the_account_list_names_an_account_a_transfer_only_sends_to() -> None:
    ctx = new_build()
    lists.build(ctx)
    cell = f"{layout.ACCOUNT_LIST.first_col}{layout.ACCOUNT_LIST.first_row}"
    named = f"VSTACK({ACCOUNT},{TO})"
    assert str(ctx[Sheet.LISTS][cell].value) == f'=IFERROR(UNIQUE(FILTER({named},{named}<>"")),)'


def test_an_accounts_money_in_gains_what_arrives_and_loses_what_leaves() -> None:
    ctx = new_build()
    performance.build(ctx)
    ws = ctx[Sheet.PERFORMANCE]
    first = str(ws[f"{performance.FLOW_COLS[0].split(':')[0]}26"].value)
    assert f"+SUMIFS({MOVED},{TO},$B26)-SUMIFS({MOVED},{ACCOUNT},$B26)" in first
    # The years and all time count no transfer: over all accounts the two cancel.
    for r in (17, 22):
        assert MOVED not in str(ws[f"{performance.FLOW_COLS[0].split(':')[0]}{r}"].value)


def test_an_accounts_shares_count_what_transfers_bring_and_take() -> None:
    ctx = new_build()
    holdings_view.build(ctx)
    line = str(ctx[Sheet.HOLDINGS_VIEW][f"O{layout.HV_HELD.first_row}"].value)
    assert f"{layout.trades(Tx.MOVED_TO)},a)-SUMIFS({SHARES}," in line
    assert f"+SUMIFS({SHARES}," in line
