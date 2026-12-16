"""A buy or a sale whose quantity is not a number above 0 is left out whole (#224): neither
its shares nor its money count, as if the row were absent. Nor does its date set the first
trade day, as for a row of unknown currency (#234)."""

from __future__ import annotations

from datetime import date

import pytest

from owlfolio.reference import calculate
from owlfolio.sheet import layout
from owlfolio.sheet.labels import Sheet, language, sheet_name
from owlfolio.sheet.layout import In, Tx
from owlfolio.trades import Kind, Trade
from shared_builds import Builds


def wrong() -> str:
    """The workbook's test, in the language being built: a Buy or a Sell, and a Quantity that
    is no number above 0. Text compares as above any number, so ISNUMBER comes with the
    comparison; an error counts as none."""
    qty = layout.column(Sheet.INPUT, In.QTY, layout.TRADE_FIRST_ROW)
    return f'((kc="buy")+(kc="sell")>0)*(1-IFERROR(ISNUMBER({qty})*({qty}>0),0))'


CODE = "KRX:005930"
#: The ticket's worked example: a deposit, then 10 shares bought for 1,000,000.
BEFORE = [
    Trade(date(2026, 1, 1), "", Kind.DEPOSIT, amount=2_000_000),
    Trade(date(2026, 1, 2), "", Kind.BUY, CODE, None, 10, 1_000_000),
]


@pytest.mark.parametrize(
    "quantity",
    [None, 0, -5, "5주", True, False],  # a boolean is no number, as the sheet's ISNUMBER says
    ids=["blank", "zero", "minus", "text", "true", "false"],
)
@pytest.mark.parametrize("kind", [Kind.BUY, Kind.SELL])
def test_a_buy_or_a_sale_with_a_wrong_quantity_changes_nothing(
    kind: Kind, quantity: float | None
) -> None:
    row = Trade(date(2026, 1, 3), "", kind, CODE, None, quantity, 600_000, 100)
    out = calculate([*BEFORE, row])
    held = out.positions[CODE]
    assert (held.quantity, held.cost_krw) == (10, 1_000_000)
    assert out.totals.realized == 0
    assert out.cash["KRW"] == 1_000_000
    assert len(BEFORE) not in out.worth  # no settled amount, as a row of unknown currency


@pytest.mark.parametrize("quantity", [None, 0, -5, "100 USD", True])
@pytest.mark.parametrize("money", ["KRW", "EUR"])
@pytest.mark.parametrize("kind", [Kind.FX_BUY, Kind.FX_SELL])
def test_an_exchange_with_a_wrong_quantity_changes_nothing(
    kind: Kind, money: str, quantity: float | None
) -> None:
    """#428: the ticket's dollars, then a row whose quantity holds text."""
    dollars = Trade(date(2026, 1, 2), "", Kind.FX_BUY, "USD", "KRW", 1000, 1_400_000)
    row = Trade(date(2026, 4, 1), "", kind, "USD", money, quantity, 140_000)
    without, out = calculate([BEFORE[0], dollars]), calculate([BEFORE[0], dollars, row])
    assert (out.cash, out.pools, out.totals) == (without.cash, without.pools, without.totals)
    assert 2 not in out.worth


def test_the_workbook_leaves_such_an_exchange_out_by_the_same_test(builds: Builds) -> None:
    """#428: text compares as above any number, so `quantity<=0` alone kept it in."""
    trades = builds.read("ko")[sheet_name(Sheet.TRADES)]
    qty = layout.column(Sheet.INPUT, In.QTY, layout.TRADE_FIRST_ROW)
    for col in (Tx.KIND, Tx.CUR2):
        formula = str(trades[f"{col}{layout.TRADE_FIRST_ROW}"].value)
        assert f"+(1-IFERROR(ISNUMBER({qty})*({qty}>0),0)))+((kc=" in formula
        assert f"({qty}<=0)" not in formula


@pytest.mark.parametrize("col", [Tx.KIND, Tx.CUR2, Tx.WRONG_QTY])
def test_the_workbook_gives_such_a_row_no_type_so_no_total_reads_it(
    builds: Builds, col: str
) -> None:
    """One condition covers the blank, the zero, the minus and the text: no test computes a
    formula, so the values themselves are checked in Google Sheets."""
    trades = builds.read("ko")[sheet_name(Sheet.TRADES)]
    assert wrong() in str(trades[f"{col}{layout.TRADE_FIRST_ROW}"].value)


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_first_trade_day_is_the_earliest_counted_row(builds: Builds, lang: str) -> None:
    """A row left out of the totals, for its quantity or its unknown currency, has no type
    in the calculation, so it does not set the first trade day the index comparisons and
    the performance sheet start from (#234). The reference calculation has no first day:
    the value is checked in Google Sheets."""
    wb = builds.read(lang)
    with language(lang):
        days, kinds = layout.trades(Tx.DAY), layout.trades(Tx.KIND)
        cell = wb[sheet_name(Sheet.LISTS)][layout.FIRST_DAY.a1]
    # With no counted row the cell is "", not 0: COUNT of the empty stand-in a failed FILTER
    # leaves was 1, and 0 read as a day (the dashboard said the index had no past close).
    earliest = f'IFERROR(MIN(FILTER({days},{kinds}<>"")),0)'
    assert cell.value == f'=LET(m,{earliest},IF(m=0,"",m))'


@pytest.mark.parametrize(
    ("lang", "start", "end"),
    [
        (
            "ko",
            "수량이 잘못돼 합계에서 뺀 매수·매도: ",
            "줄 (그 줄의 현금 이동도 뺐습니다). 입력 시트에서 수량 필요 줄의 수량을 고치세요.  ",
        ),
        (
            "en",
            "Left out of the totals, wrong quantity: ",
            " Buy/Sell row(s) (their cash movements too). Fix the rows marked Quantity needed "
            "on the input sheet.  ",
        ),
    ],
)
def test_the_dashboards_warning_begins_by_counting_the_rows_left_out(
    builds: Builds, lang: str, start: str, end: str
) -> None:
    """The decided words, first on the line, which does not wrap (#224). The count is of the
    trade calculation's flags: one on each such row with a type and a date, a row of unknown
    currency included."""
    wb = builds.read(lang)
    with language(lang):  # sheet names are in the language too
        lists = wb[sheet_name(Sheet.LISTS)]
        flags = layout.column(Sheet.TRADES, Tx.WRONG_QTY, layout.TRADE_FIRST_ROW)
    # Each kind has a cell of its own, in the line's order (#300).
    kinds = layout.WARNING_KINDS
    first, third = (str(lists[f"{kinds.first_col}{kinds.first_row + i}"].value) for i in (0, 2))
    assert first == f'=LET(n,SUM({flags}),IF(n>0,"{start}"&n&"{end}",""))'
    # The rows with no amount follow (#360), then the currencies left out of the total (#259).
    assert third.startswith("=IFERROR(")
