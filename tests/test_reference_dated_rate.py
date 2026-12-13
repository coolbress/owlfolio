"""The reference model values a foreign row at its own day's rate (#50, step ③ of #47's order).

Money coming in takes the day's rate before the average held; money going out takes it only
when none of the currency is held; a buy's shortfall is converted at it. Amounts are worked
by hand in the won.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import date

import pytest

from owlfolio import sample
from owlfolio.reference import Result, calculate, rate_on
from owlfolio.trades import Kind, Trade

#: No rate on the 3rd and the 4th, a weekend: the 2nd's holds.
RATES = {"USD": {date(2026, 1, 2): 1300.0, date(2026, 1, 5): 1400.0, date(2026, 1, 9): 1500.0}}
EURO = {"EUR": {date(2026, 1, 2): 1600.0}}


def _day(n: int) -> date:
    return date(2026, 1, n)


def _usd(n: int, kind: Kind, amount: float, code: str | None = None,
         quantity: float | None = None, fee: float | None = None) -> Trade:  # fmt: skip
    return Trade(_day(n), "A", kind, code, "USD", quantity, amount, fee)


#: 1,000 dollars bought for 1,200,000 won: an average of 1,200.
HELD = Trade(_day(2), "A", Kind.FX_BUY, "USD", None, 1000, 1_200_000)


def _run(*trades: Trade, today: dict[str, float] | None = None) -> Result:
    return calculate(trades, today=today, dated=RATES)


def test_the_rate_of_a_day_is_the_last_one_on_or_before_it() -> None:
    assert rate_on(RATES, "USD", _day(5)) == 1400
    assert rate_on(RATES, "USD", _day(4)) == 1300
    assert rate_on(RATES, "USD", _day(31)) == 1500
    assert rate_on(RATES, "USD", _day(1)) is None  # before the first rate
    assert rate_on(RATES, "EUR", _day(5)) is None
    assert rate_on(None, "USD", _day(5)) is None


@pytest.mark.parametrize(
    "kind", [Kind.DEPOSIT, Kind.DIVIDEND, Kind.INTEREST, Kind.RETURN_OF_CAPITAL]
)
def test_money_coming_in_takes_its_days_rate_before_the_average(kind: Kind) -> None:
    out = _run(HELD, _usd(5, kind, 100))
    assert out.worth[1] == 140_000  # the 5th's 1,400, not the average 1,200
    assert out.pools["USD"].units == 1100
    assert out.pools["USD"].basis_krw == 1_340_000


def test_a_sale_is_worth_its_days_rate_and_so_is_its_gain() -> None:
    out = _run(HELD, _usd(2, Kind.BUY, 500, "AAPL", 5), _usd(5, Kind.SELL, 600, "AAPL", 5))
    assert out.worth[2] == 840_000
    # The five shares cost 500 dollars at the average: 600,000.
    assert out.totals.realized == pytest.approx(240_000)


@pytest.mark.parametrize(
    ("amount", "realized"), [(100, 20_000), (1100, 340_000)], ids=["below the cost", "beyond it"]
)
def test_a_return_of_capital_books_the_rates_difference(amount: float, realized: float) -> None:
    """1,000 dollars of shares at 1,200: the cost falls at 1,200, the money comes at 1,400."""
    out = _run(
        replace(HELD, quantity=2000, amount=2_400_000),
        _usd(2, Kind.BUY, 1000, "AAPL", 5),
        _usd(5, Kind.RETURN_OF_CAPITAL, amount, "AAPL"),
    )
    cost = out.positions["AAPL"].cost_krw
    assert cost == pytest.approx(1_200_000 - 1200 * min(amount, 1000))
    assert out.totals.realized == pytest.approx(realized)
    # What is held at cost, less the money put in (none), is the gain the parts add up to.
    held = out.cash["KRW"] + out.pools["USD"].basis_krw + cost
    assert held == pytest.approx(out.totals.realized + out.totals.income + out.totals.fx_gain)


@pytest.mark.parametrize("tax", [15, 100])  # 100: nothing is left, and the tax still counts
def test_tax_on_a_dividend_is_at_the_same_rate(tax: float) -> None:
    out = _run(HELD, _usd(5, Kind.DIVIDEND, 100, "AAPL", fee=tax))
    assert out.totals.income == (100 - tax) * 1400
    assert out.totals.tax == tax * 1400


def test_money_going_out_keeps_the_average_while_some_is_held() -> None:
    out = _run(HELD, _usd(5, Kind.WITHDRAWAL, 100), _usd(5, Kind.FEE, 10))
    assert out.worth[1] == 120_000
    assert out.worth[2] == 12_000
    assert out.totals.fx_gain == 0


def test_interest_below_zero_goes_out_at_the_average() -> None:
    out = _run(HELD, _usd(5, Kind.INTEREST, -1000))
    assert out.worth[1] == -1_200_000
    assert (out.pools["USD"].units, out.pools["USD"].basis_krw) == (0, 0)


def test_money_going_out_with_none_held_takes_its_days_rate() -> None:
    out = _run(_usd(5, Kind.WITHDRAWAL, 100))
    assert out.worth[0] == 140_000
    assert out.pools["USD"].units == -100
    assert out.pools["USD"].basis_krw == -140_000
    assert out.totals.fx_gain == 0


def test_a_shortfall_is_converted_at_the_days_rate_not_todays() -> None:
    out = _run(HELD, _usd(5, Kind.BUY, 1500, "AAPL", 5), today={"USD": 2000})
    # 1,200,000 held, and 500 dollars more at 1,400.
    assert out.positions["AAPL"].cost_krw == pytest.approx(1_900_000)
    assert out.cash["KRW"] == -1_900_000  # 1,200,000 for the exchange, 700,000 here
    assert out.totals.fx_gain == pytest.approx(0)


def test_a_shortfall_on_a_day_without_a_rate_takes_todays() -> None:
    buy = _usd(1, Kind.BUY, 10, "AAPL", 1)
    out = _run(buy, today={"USD": 2000})
    assert out.positions["AAPL"].cost_krw == 20_000
    with pytest.raises(ValueError, match="today's rate"):
        _run(buy)


def test_money_coming_in_on_a_day_without_a_rate_falls_back_to_the_average() -> None:
    first = replace(HELD, day=_day(1), order=1)  # numbered, so before the day's deposit
    out = _run(first, _usd(1, Kind.DEPOSIT, 100))
    assert out.worth[1] == 120_000
    with pytest.raises(ValueError, match="today's rate"):
        _run(_usd(1, Kind.DEPOSIT, 100))  # none held either


def test_an_exchange_between_two_foreign_currencies_given_none_held_takes_the_days_rate() -> None:
    swap = Trade(_day(5), "A", Kind.FX_BUY, "EUR", "USD", 90, 100)
    out = _run(swap)
    assert out.pools["EUR"].basis_krw == 140_000
    assert out.pools["USD"].basis_krw == -140_000


def test_an_exchange_with_the_base_keeps_its_own_rate() -> None:
    out = _run(HELD, Trade(_day(5), "A", Kind.FX_SELL, "USD", None, 1000, 1_250_000))
    assert out.totals.fx_gain == 50_000


def test_money_in_the_base_needs_no_rate() -> None:
    out = calculate([Trade(_day(5), "A", Kind.DEPOSIT, amount=1000)], dated=EURO)
    assert out.totals.net_in == 1000


@pytest.mark.parametrize("example", [sample.WALKTHROUGH, sample.EDGE_CASES], ids=["walk", "edge"])
def test_without_dated_rates_nothing_changes(example: sample.Example) -> None:
    today = {"USD": 1450.0, "JPY": 9.5, "EUR": 1600.0, "HKD": 180.0, "CNY": 200.0}
    plain = calculate(example.trades, today=today)
    assert calculate(example.trades, today=today, dated={}) == plain
