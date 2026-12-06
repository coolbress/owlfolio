"""The reference model's Fee, Transfer and Return of capital (#75).

A position stays one per code across accounts; an account keeps only its own quantity
and cash, and its cost is that quantity at the code's average cost (owner, 2026-12-07).
"""

from __future__ import annotations

from datetime import date

import pytest

from owlfolio.reference import calculate
from owlfolio.trades import SHEET_KINDS, Kind, Trade

CODE = "KRX:005930"
GENERAL, ISA = "General", "ISA"


def day(n: int) -> date:
    return date(2026, 1, n)


def held() -> list[Trade]:
    """40 shares at a cost of 2,800,000, bought in the general account."""
    return [
        Trade(day(1), GENERAL, Kind.DEPOSIT, amount=10_000_000),
        Trade(day(2), GENERAL, Kind.BUY, CODE, None, 40, 2_800_000),
    ]


def test_the_sheet_offers_only_the_types_its_formulas_calculate() -> None:
    assert not {Kind.FEE, Kind.TRANSFER, Kind.RETURN_OF_CAPITAL} & set(SHEET_KINDS)


def test_a_fee_lowers_cash_and_counts_as_a_cost_but_not_as_money_out() -> None:
    before = calculate(held())
    after = calculate([*held(), Trade(day(3), GENERAL, Kind.FEE, amount=3000)])
    assert after.cash["KRW"] == before.cash["KRW"] - 3000
    assert after.totals.fees == 3000
    assert after.totals.net_in == before.totals.net_in
    assert after.totals.realized == before.totals.realized
    assert after.accounts[GENERAL].cash["KRW"] == before.cash["KRW"] - 3000


def test_a_fee_in_a_foreign_currency_leaves_the_pool_at_its_average() -> None:
    trades = [
        Trade(day(1), GENERAL, Kind.DEPOSIT, amount=1_300_000),
        Trade(day(2), GENERAL, Kind.FX_BUY, "USD", None, 1000, 1_300_000),
        Trade(day(3), GENERAL, Kind.FEE, None, "USD", None, 2),
    ]
    out = calculate(trades)
    assert out.totals.fees == pytest.approx(2600)
    assert out.totals.fx_gain == 0
    assert out.pools["USD"].units == 998
    assert out.pools["USD"].basis_krw == pytest.approx(1_300_000 - 2600)


def test_a_transfer_of_shares_moves_quantity_and_its_share_of_cost_and_books_no_gain() -> None:
    plain = calculate(held())
    out = calculate([*held(), Trade(day(3), GENERAL, Kind.TRANSFER, CODE, None, 10, None,
                                    None, ISA)])  # fmt: skip
    assert out.positions[CODE] == plain.positions[CODE]  # still one position
    assert out.accounts[GENERAL].quantity[CODE] == 30
    assert out.accounts[ISA].quantity[CODE] == 10
    assert out.account_cost(GENERAL, CODE) == pytest.approx(2_100_000)
    assert out.account_cost(ISA, CODE) == pytest.approx(700_000)
    assert out.totals == plain.totals
    assert out.cash == plain.cash


def test_a_sale_after_a_transfer_books_the_same_gain_as_without_it() -> None:
    sale = Trade(day(4), ISA, Kind.SELL, CODE, None, 10, 900_000)
    plain = calculate([*held(), sale])
    moved = calculate([*held(), Trade(day(3), GENERAL, Kind.TRANSFER, CODE, None, 10, None,
                                      None, ISA), sale])  # fmt: skip
    assert moved.totals.realized == pytest.approx(plain.totals.realized)
    assert moved.totals.realized == pytest.approx(200_000)


def test_a_transfer_of_money_moves_cash_between_accounts_only() -> None:
    plain = calculate(held())
    out = calculate([*held(), Trade(day(3), GENERAL, Kind.TRANSFER, None, "KRW", None, 1_000_000,
                                    None, ISA)])  # fmt: skip
    assert out.cash == plain.cash
    assert out.totals == plain.totals
    assert out.accounts[ISA].cash["KRW"] == 1_000_000
    assert out.accounts[GENERAL].cash["KRW"] == plain.cash["KRW"] - 1_000_000


def test_foreign_money_carries_its_cost_to_the_other_account() -> None:
    trades = [
        Trade(day(1), GENERAL, Kind.DEPOSIT, amount=1_300_000),
        Trade(day(2), GENERAL, Kind.FX_BUY, "USD", None, 1000, 1_300_000),
        Trade(day(3), GENERAL, Kind.TRANSFER, None, "USD", None, 400, None, ISA),
    ]
    out = calculate(trades)
    assert out.pools["USD"].units == 1000
    assert out.accounts[ISA].cash["USD"] == 400
    assert out.account_cash_cost(ISA, "USD") == pytest.approx(520_000)
    assert out.account_cash_cost(GENERAL, "USD") == pytest.approx(780_000)


@pytest.mark.parametrize("to", [None, "", GENERAL])
def test_a_transfer_with_no_other_account_moves_nothing(to: str | None) -> None:
    plain = calculate(held())
    out = calculate([*held(), Trade(day(3), GENERAL, Kind.TRANSFER, CODE, None, 10, None,
                                    None, to)])  # fmt: skip
    assert out.accounts == plain.accounts


def test_accounts_keep_what_each_row_did_in_them() -> None:
    out = calculate(held())
    assert out.accounts[GENERAL].quantity == {CODE: 40}
    assert out.accounts[GENERAL].cash == {"KRW": 7_200_000}


def test_a_return_of_capital_lowers_cost_and_is_not_income() -> None:
    trades = [
        Trade(day(1), GENERAL, Kind.DEPOSIT, amount=1_300_000),
        Trade(day(2), GENERAL, Kind.FX_BUY, "USD", None, 1000, 1_300_000),
        Trade(day(3), GENERAL, Kind.BUY, "NASDAQ:ABC", "USD", 1, 3),
        Trade(day(4), GENERAL, Kind.RETURN_OF_CAPITAL, "NASDAQ:ABC", "USD", None, 5),
    ]
    out = calculate(trades)
    held_ = out.positions["NASDAQ:ABC"]
    assert held_.cost == 0
    assert held_.cost_krw == pytest.approx(0)
    assert held_.quantity == 1
    assert out.totals.realized == pytest.approx(2 * 1300)  # the 2 USD beyond the cost
    assert out.totals.income == 0
    assert out.cash["USD"] == pytest.approx(1000 - 3 + 5)


def test_a_return_of_capital_below_the_cost_books_no_gain() -> None:
    out = calculate(
        [
            *held(),
            Trade(day(3), GENERAL, Kind.RETURN_OF_CAPITAL, CODE, None, None, 280_000),
        ]
    )
    assert out.positions[CODE].cost == pytest.approx(2_520_000)
    assert out.positions[CODE].cost_krw == pytest.approx(2_520_000)
    assert out.totals.realized == 0
    assert out.totals.income == 0


def test_a_reverse_split_is_a_split_below_zero() -> None:
    out = calculate([*held(), Trade(day(3), GENERAL, Kind.SPLIT, CODE, None, -30)])
    assert out.positions[CODE].quantity == 10
    assert out.accounts[GENERAL].quantity[CODE] == 10


def test_base_cash_costs_its_amount_in_an_account() -> None:
    out = calculate(held())
    assert out.account_cash_cost(GENERAL, "KRW") == 7_200_000


def test_a_return_of_capital_on_a_code_not_held_is_all_gain_and_makes_no_position() -> None:
    out = calculate([Trade(day(1), GENERAL, Kind.RETURN_OF_CAPITAL, CODE, None, None, 500)])
    assert out.totals.realized == 500
    assert out.positions == {}


def test_a_return_of_capital_of_nothing_or_less_changes_no_cost() -> None:
    row = Trade(day(3), GENERAL, Kind.RETURN_OF_CAPITAL, CODE, None, None, -100)
    assert calculate([*held(), row]).positions == calculate(held()).positions
    assert calculate([*held(), row]).totals.realized == 0


def test_an_account_lists_no_currency_it_never_touched() -> None:
    out = calculate(
        [
            Trade(day(1), GENERAL, Kind.DEPOSIT, amount=1_300_000),
            Trade(day(2), GENERAL, Kind.FX_BUY, "USD", None, 1000, 1_300_000),
            Trade(day(3), ISA, Kind.DEPOSIT, amount=5000),
        ]
    )
    assert out.accounts[ISA].cash == {"KRW": 5000}
