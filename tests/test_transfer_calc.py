"""What a transfer moves between two accounts (#75, piece C3): the moved columns, the account
list, the performance sheet's accounts and the holdings view's line. Google Sheets is not run:
the tests read the built formulas."""

from __future__ import annotations

from datetime import date

from owlfolio.reference import calculate
from owlfolio.sheet import layout
from owlfolio.sheet.context import new_build
from owlfolio.sheet.labels import Sheet
from owlfolio.sheet.layout import In, Tx
from owlfolio.sheet.sheets import holdings_view, lists, performance, trades
from owlfolio.trades import Kind, Trade

TO, ACCOUNT = layout.trades(Tx.MOVED_TO), layout.trades(Tx.ACCOUNT)
MOVED, SHARES = layout.trades(Tx.MOVED_KRW), layout.trades(Tx.MOVED_QTY)


def test_only_a_transfer_to_another_account_moves_anything() -> None:
    ctx = new_build()
    trades.build(ctx)
    ws = ctx[Sheet.TRADES]
    to, account = trades.c(Tx.TO_ACCOUNT), trades.c(Tx.ACCOUNT)
    for col in (Tx.MOVED_QTY, Tx.MOVED_KRW, Tx.MOVED_TO):
        formula = str(ws[f"{col}{trades.FIRST}"].value)
        assert f'="{Kind.TRANSFER.value}")' in formula
        assert f'*({account}<>"")*({to}<>"")*({to}<>{account})' in formula
        # Only a number above zero moves: the quantity of shares, else the amount.
        size = f'IF({trades.c(Tx.CODE)}<>"",{trades.c(Tx.QTY)},{trades.c(Tx.AMOUNT)})'
        assert f"*ISNUMBER({size})*({size}>0)>0)" in formula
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
    # One name for those differing only in case, the first spelling (no UNIQUE, which
    # tells case apart while the sums do not).
    first = "FILTER(n,XMATCH(n,n)=SEQUENCE(ROWS(n)))"
    formula = str(ctx[Sheet.LISTS][cell].value)
    assert formula == f'=IFERROR(LET(n,FILTER({named},{named}<>""),{first}),)'


def test_account_names_lose_their_spaces_as_they_are_pulled() -> None:
    ctx = new_build()
    trades.build(ctx)
    for col, source in ((Tx.ACCOUNT, In.ACCOUNT), (Tx.TO_ACCOUNT, In.TO_ACCOUNT)):
        formula = str(ctx[Sheet.TRADES][f"{col}{trades.FIRST}"].value)
        assert f"TRIM({trades.src(source)})" in formula


def test_a_share_transfer_or_a_sale_beyond_its_accounts_shares_is_marked() -> None:
    ctx = new_build()
    trades.build(ctx)
    formula = str(ctx[Sheet.TRADES][f"{Tx.MOVED_SHORT}{trades.FIRST}"].value)
    account, to, moved = (trades.c(x) for x in (Tx.ACCOUNT, Tx.MOVED_TO, Tx.MOVED_QTY))
    # The account's own shares, up to this row: its trades, plus received, less sent.
    assert f"SUMIFS({trades.c(Tx.QTY_CHANGE)},{account},s," in formula
    assert f"+SUMIFS({moved},{to},s," in formula
    assert f"-SUMIFS({moved},{account},s," in formula
    assert f',{trades.c(Tx.HOLD_ORDER)},"<="&h' in formula
    assert 'IF((q>0)+(t="sell")*(a<>"")>0,IF(ROUND(' in formula
    assert ",8)<0,1,0),0)" in formula


def test_the_reference_reads_one_name_per_account() -> None:
    day = date(2026, 1, 5)
    # A To account on a row that is no transfer names nothing and picks no spelling.
    rows = [Trade(day, "ISA ", Kind.DEPOSIT, amount=1000, to_account="Pension"),
            Trade(day, "isa", Kind.DEPOSIT, amount=500),
            Trade(day, " 일반", Kind.TRANSFER, amount=300, to_account="Isa"),
            Trade(day, "ISA", Kind.TRANSFER, amount=100, to_account="isa ")]  # fmt: skip
    accounts = calculate(rows).accounts
    assert set(accounts) == {"ISA", "일반"}
    # 1000 + 500 + 300 arrived; the last row sends to itself and moves nothing.
    assert accounts["ISA"].cash == {"KRW": 1800}
    assert accounts["일반"].cash == {"KRW": -300}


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
    at = f"{holdings_view.BY_ACCOUNT}{layout.HV_HELD.first_row}"
    line = str(ctx[Sheet.HOLDINGS_VIEW][at].value)
    assert f"{layout.trades(Tx.MOVED_TO)},a)-SUMIFS({SHARES}," in line
    assert f"+SUMIFS({SHARES}," in line
