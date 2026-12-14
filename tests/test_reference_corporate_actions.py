"""The reference model's merger, spin-off and demerger (#75).

A row reads like a currency exchange: Code is the new stock received, Quantity the shares
received, Currency the old stock given up, Amount as the type says. A row acts on the old
stock in its own Account only (decided 2026-12-07); a position stays one per code.
"""

from __future__ import annotations

from datetime import date

import pytest

from owlfolio.reference import calculate, share_of
from owlfolio.trades import Kind, Trade

GENERAL, ISA = "General", "ISA"


def day(n: int) -> date:
    return date(2026, 1, n)


def holding(
    code: str, shares: float, cost: float, account: str = GENERAL, n: int = 2
) -> list[Trade]:
    return [
        Trade(day(1), account, Kind.DEPOSIT, amount=1_000_000_000),
        Trade(day(n), account, Kind.BUY, code, "KRW", shares, cost),
    ]


def row(kind: Kind, new: str, old: str, got: float, amount: float, account: str = GENERAL) -> Trade:
    return Trade(day(5), account, kind, new, old, got, amount)


def test_a_merger_moves_all_the_old_stocks_shares_and_cost_and_books_no_gain() -> None:
    plain = calculate(holding("KRX:AAA", 100, 1_000_000))
    out = calculate(
        [*holding("KRX:AAA", 100, 1_000_000), row(Kind.MERGER, "KRX:BBB", "KRX:AAA", 50, 100)]
    )
    assert out.positions["KRX:AAA"].quantity == 0
    assert out.positions["KRX:AAA"].cost == pytest.approx(0)
    assert out.positions["KRX:BBB"].quantity == 50
    assert out.positions["KRX:BBB"].cost_krw == pytest.approx(1_000_000)
    assert out.totals == plain.totals
    assert out.cash == plain.cash
    assert out.accounts[GENERAL].quantity["KRX:BBB"] == 50
    assert out.accounts[GENERAL].quantity["KRX:AAA"] == 0


def test_a_merger_of_some_shares_moves_that_share_of_the_cost() -> None:
    out = calculate(
        [*holding("KRX:AAA", 100, 1_000_000), row(Kind.MERGER, "KRX:BBB", "KRX:AAA", 20, 40)]
    )
    assert out.positions["KRX:AAA"].quantity == 60
    assert out.positions["KRX:AAA"].cost == pytest.approx(600_000)
    assert out.positions["KRX:BBB"].cost == pytest.approx(400_000)


def test_a_ticker_change_is_a_merger_with_the_same_quantity() -> None:
    out = calculate(
        [*holding("KRX:AAA", 100, 1_000_000), row(Kind.MERGER, "KRX:NEW", "KRX:AAA", 100, 100)]
    )
    assert out.positions["KRX:NEW"].quantity == 100
    assert out.positions["KRX:NEW"].cost_krw == pytest.approx(1_000_000)
    assert out.positions["KRX:AAA"].quantity == 0


@pytest.mark.parametrize("typed", [0.2026, 20.26])
def test_a_spin_off_moves_the_printed_share_of_cost_and_keeps_the_old_shares(typed: float) -> None:
    out = calculate(
        [*holding("NYSE:GE", 100, 10_000_000), row(Kind.SPIN_OFF, "NYSE:GEV", "NYSE:GE", 25, typed)]
    )
    assert out.positions["NYSE:GE"].quantity == 100
    assert out.positions["NYSE:GE"].cost_krw == pytest.approx(7_974_000)
    assert out.positions["NYSE:GEV"].quantity == 25
    assert out.positions["NYSE:GEV"].cost_krw == pytest.approx(2_026_000)
    assert out.totals.realized == 0


def test_a_demerger_shrinks_the_old_quantity_and_cost_by_the_ratio_and_moves_that_cost() -> None:
    out = calculate(
        [*holding("KRX:LG", 100, 5_000_000), row(Kind.DEMERGER, "KRX:LX", "KRX:LG", 44, 0.088)]
    )
    assert out.positions["KRX:LG"].quantity == pytest.approx(
        91.2
    )  # 0.2 share is a fraction to sell
    assert out.positions["KRX:LG"].cost_krw == pytest.approx(4_560_000)
    assert out.positions["KRX:LX"].quantity == 44
    assert out.positions["KRX:LX"].cost_krw == pytest.approx(440_000)


def test_a_row_acts_on_its_own_account_only() -> None:
    held = [*holding("KRX:LG", 60, 3_000_000), *holding("KRX:LG", 40, 2_000_000, ISA, 3)]
    out = calculate([*held, row(Kind.DEMERGER, "KRX:LX", "KRX:LG", 4, 0.1, ISA)])
    assert out.accounts[GENERAL].quantity["KRX:LG"] == 60
    assert out.accounts[ISA].quantity["KRX:LG"] == pytest.approx(36)
    assert out.accounts[ISA].quantity["KRX:LX"] == 4
    assert out.positions["KRX:LG"].quantity == pytest.approx(96)
    assert out.positions["KRX:LG"].cost_krw == pytest.approx(
        4_800_000
    )  # 4 of 100 shares' cost left
    assert out.positions["KRX:LX"].cost_krw == pytest.approx(200_000)


@pytest.mark.parametrize(
    ("typed", "result"),
    [
        ("20.26%", 0.2026),
        (0.2026, 0.2026),
        (20.26, 0.2026),
        (1, 1),
        (100, 1),
        (0, 0),
        (0.088, 0.088),
    ],
)
def test_a_ratio_is_read_as_a_share(typed: float | str, result: float) -> None:
    value = (
        float(typed.rstrip("%")) / 100 if isinstance(typed, str) else typed
    )  # as Sheets stores it
    assert share_of(value) == pytest.approx(result)


@pytest.mark.parametrize("typed", [-0.1, 100.5, 250])
def test_a_ratio_below_zero_or_above_a_whole_is_none(typed: float) -> None:
    assert share_of(typed) is None


@pytest.mark.parametrize("kind", [Kind.MERGER, Kind.SPIN_OFF, Kind.DEMERGER])
@pytest.mark.parametrize(
    "old",
    ["KRX:NOT_HELD", "KRX:AAA", "", None],  # not held; the same as the new stock; no old stock
)
def test_a_row_without_a_held_old_stock_changes_nothing(kind: Kind, old: str | None) -> None:
    held = holding("KRX:AAA", 100, 1_000_000)
    plain = calculate(held)
    out = calculate(
        [
            *held,
            Trade(day(5), GENERAL, kind, "KRX:AAA" if old == "KRX:AAA" else "KRX:NEW", old, 5, 0.1),
        ]
    )
    assert out.positions == plain.positions
    assert out.accounts == plain.accounts


def test_a_row_for_an_account_that_does_not_hold_the_old_stock_changes_nothing() -> None:
    held = holding("KRX:AAA", 100, 1_000_000)
    out = calculate([*held, row(Kind.MERGER, "KRX:BBB", "KRX:AAA", 5, 10, ISA)])
    assert out.positions == calculate(held).positions


def test_a_ratio_out_of_range_changes_nothing() -> None:
    held = holding("KRX:AAA", 100, 1_000_000)
    out = calculate([*held, row(Kind.DEMERGER, "KRX:BBB", "KRX:AAA", 5, 250)])
    assert out.positions == calculate(held).positions


def test_a_merger_asking_for_more_than_the_account_holds_gives_up_what_it_holds() -> None:
    out = calculate(
        [*holding("KRX:AAA", 100, 1_000_000), row(Kind.MERGER, "KRX:BBB", "KRX:AAA", 5, 500)]
    )
    assert out.positions["KRX:AAA"].quantity == 0
    assert out.positions["KRX:BBB"].cost_krw == pytest.approx(1_000_000)


@pytest.mark.parametrize("kind", [Kind.MERGER, Kind.SPIN_OFF, Kind.DEMERGER])
@pytest.mark.parametrize(("got", "amount"), [(5, -50), (5, 0), (0, 0.1), (-5, 0.1)])
def test_a_row_with_nothing_given_or_nothing_received_changes_nothing(
    kind: Kind, got: float, amount: float
) -> None:
    held = holding("KRX:AAA", 100, 1_000_000)
    out = calculate([*held, row(kind, "KRX:BBB", "KRX:AAA", got, amount)])
    assert out.positions == calculate(held).positions
    assert out.accounts == calculate(held).accounts


def test_a_closed_old_position_keeps_no_cost() -> None:
    out = calculate(
        [*holding("KRX:AAA", 3, 1_000_000), row(Kind.MERGER, "KRX:BBB", "KRX:AAA", 3, 3)]
    )
    assert out.positions["KRX:AAA"].cost == 0
    assert out.positions["KRX:AAA"].cost_krw == 0


@pytest.mark.parametrize(
    ("kind", "amount", "left"), [(Kind.MERGER, 10, 0), (Kind.DEMERGER, 1, 0), (Kind.SPIN_OFF, 1, 4)]
)
def test_an_account_holding_more_than_all_that_is_held_gives_up_at_most_all(
    kind: Kind, amount: float, left: float
) -> None:
    # The other account sold 6 it did not have: 4 held in all, 10 in this account.
    sold = Trade(day(3), ISA, Kind.SELL, "KRX:AAA", "KRW", 6, 600_000)
    out = calculate(
        [*holding("KRX:AAA", 10, 1_000_000), sold, row(kind, "KRX:BBB", "KRX:AAA", 5, amount)]
    )
    assert out.positions["KRX:AAA"].quantity == left
    assert out.positions["KRX:AAA"].cost == pytest.approx(0)
    assert out.positions["KRX:BBB"].cost == pytest.approx(400_000)


def test_corporate_actions_of_one_day_run_in_the_order_written() -> None:
    held = holding("KRX:AAA", 100, 1_000_000)
    spin = row(Kind.SPIN_OFF, "KRX:CCC", "KRX:BBB", 5, 0.5)
    merge = row(Kind.MERGER, "KRX:BBB", "KRX:AAA", 100, 100)
    out = calculate([*held, merge, spin])  # merged into B first, then B spins off C
    assert out.positions["KRX:CCC"].cost_krw == pytest.approx(500_000)
    out = calculate([*held, spin, merge])  # B is not held when the spin-off is written
    assert "KRX:CCC" not in out.positions


def test_a_demerger_that_would_leave_less_than_dust_moves_everything() -> None:
    """The sheet gives up all of a code when what stays is under DUST (`IF(h-w<0.001,h,w)`),
    so the cost goes whole to the new stock and none is lost (#426)."""
    out = calculate(
        [*holding("KRX:OLD", 0.0015, 1_000_000), row(Kind.DEMERGER, "KRX:NEW", "KRX:OLD", 1, 0.5)]
    )
    assert out.positions["KRX:OLD"].quantity == 0
    assert out.positions["KRX:OLD"].cost_krw == 0
    assert out.positions["KRX:NEW"].cost_krw == pytest.approx(1_000_000)
    assert out.accounts[GENERAL].quantity["KRX:OLD"] == 0


def test_a_merger_that_would_leave_less_than_dust_moves_everything() -> None:
    out = calculate(
        [*holding("KRX:OLD", 100, 1_000_000), row(Kind.MERGER, "KRX:NEW", "KRX:OLD", 5, 99.9995)]
    )
    assert out.positions["KRX:OLD"].quantity == 0
    assert out.positions["KRX:NEW"].cost_krw == pytest.approx(1_000_000)


def test_less_than_dust_held_in_the_account_is_none_held() -> None:
    held = holding("KRX:OLD", 0.0005, 500_000)
    out = calculate([*held, row(Kind.DEMERGER, "KRX:NEW", "KRX:OLD", 1, 0.5)])
    assert out.positions == calculate(held).positions
