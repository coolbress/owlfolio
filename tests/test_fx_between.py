"""A conversion between two foreign currencies in one row (#49, decided 2026-12-02).

The currency received or given is the row's Code and the other its Currency, as on any
exchange row. The money given leaves its pool at the pool's average cost in the base, and
that cost moves into the pool of the money received: no FX gain is booked until foreign
money comes back to the base. The numbers are #49's worked example, worked by hand.
"""

from __future__ import annotations

from datetime import date

import pytest

from owlfolio.reference import Pool, calculate
from owlfolio.trades import Kind, Trade

D1, D2, D3 = date(2026, 1, 5), date(2026, 1, 6), date(2026, 1, 7)
#: 1,000 USD bought for 1,300,000 KRW: an average of 1,300.
DOLLARS = Trade(D1, "a", Kind.FX_BUY, "USD", "KRW", quantity=1000, amount=1_300_000)


def test_euros_bought_with_dollars_carry_the_dollars_cost() -> None:
    """`Buy currency · EUR · USD · 920 · 1,000`: 1,000 USD and their 1,300,000 leave the
    dollars, and 920 EUR start at a cost of 1,300,000. No FX gain."""
    out = calculate([DOLLARS, Trade(D2, "a", Kind.FX_BUY, "EUR", "USD", 920, 1000)])
    assert out.totals.fx_gain == pytest.approx(0)
    assert out.pools["USD"] == Pool(0, pytest.approx(0))  # type: ignore[arg-type]
    assert out.pools["EUR"] == Pool(920, pytest.approx(1_300_000))  # type: ignore[arg-type]
    assert out.cash == {"KRW": -1_300_000, "USD": 0, "EUR": 920}


EUROS = Trade(D2, "a", Kind.FX_BUY, "EUR", "USD", 920, 1000)
#: The same conversion written from the other side: 1,000 USD sold for 920 EUR.
EUROS_OTHER_SIDE = Trade(D2, "a", Kind.FX_SELL, "USD", "EUR", 1000, 920)
BACK_TO_WON = Trade(D3, "a", Kind.FX_SELL, "EUR", "KRW", 920, 1_600_000)


@pytest.mark.parametrize("euros", [EUROS, EUROS_OTHER_SIDE])
def test_the_fx_gain_is_booked_once_when_the_money_comes_back_to_the_base(
        euros: Trade) -> None:  # fmt: skip
    """#49's example: 1,300,000 KRW -> 1,000 USD -> 920 EUR, later sold for 1,600,000
    KRW. The euros cost 1,300,000, so the last row books +300,000, and only it."""
    out = calculate([DOLLARS, euros, BACK_TO_WON])
    assert out.totals.fx_gain == pytest.approx(300_000)
    assert out.worth == pytest.approx({0: 1_300_000, 1: 1_300_000, 2: 1_600_000})
    assert out.cash == {"KRW": 300_000, "USD": 0, "EUR": 0}
    assert out.pools["EUR"] == Pool(0, pytest.approx(0))  # type: ignore[arg-type]


def test_the_fee_is_in_the_rows_currency() -> None:
    """A Buy currency gives its amount and the fee (1,005 USD); a Sell currency receives
    its amount less the fee (915 EUR). Both at the dollars' 1,300."""
    bought = calculate([DOLLARS, Trade(D2, "a", Kind.FX_BUY, "EUR", "USD", 920, 1000, 5)])
    assert bought.cash["USD"] == -5
    assert bought.pools["EUR"] == Pool(920, pytest.approx(1005 * 1300))  # type: ignore[arg-type]
    sold = calculate([DOLLARS, Trade(D2, "a", Kind.FX_SELL, "USD", "EUR", 600, 920, 5)])
    assert sold.cash == {"KRW": -1_300_000, "USD": 400, "EUR": 915}
    assert sold.pools["EUR"] == Pool(915, pytest.approx(600 * 1300))  # type: ignore[arg-type]
    assert sold.pools["USD"] == Pool(400, pytest.approx(400 * 1300))  # type: ignore[arg-type]


def test_giving_more_than_is_held_carries_the_excess_at_the_average() -> None:
    """#47's overdraw rule: 1,500 USD given with 1,000 held at 1,300. The 1,000 leave with
    their cost and the 500 beyond at their value, 1,300 each: the dollars owe 500 at
    650,000, the euros cost 1,950,000, and no FX gain is booked."""
    out = calculate([DOLLARS, Trade(D2, "a", Kind.FX_BUY, "EUR", "USD", 1380, 1500)])
    assert out.totals.fx_gain == pytest.approx(0)
    assert out.pools["USD"] == Pool(-500, pytest.approx(-650_000))  # type: ignore[arg-type]
    assert out.pools["EUR"] == Pool(1380, pytest.approx(1_950_000))  # type: ignore[arg-type]


def test_giving_a_currency_none_of_which_is_held_needs_todays_rate() -> None:
    """As for a withdrawal with none held, the cost would be today's rate: the model
    leaves such a row out of what it can check."""
    with pytest.raises(ValueError, match="today's rate"):
        calculate([Trade(D2, "a", Kind.FX_BUY, "EUR", "USD", 920, 1000)])


def test_a_cost_that_comes_back_into_the_currency_it_left() -> None:
    """The rows #49's edge sample piece is to add: 1,000 EUR at 1,600, then 200 EUR to 30,000 JPY,
    15,000 JPY back to 90 EUR, the other 15,000 JPY sold for 140,000 KRW. The yen cost
    320,000; half of it, 160,000, goes back into the euros, which hold 890 at 1,440,000;
    the last row books 140,000 - 160,000."""
    out = calculate([
        Trade(D1, "a", Kind.FX_BUY, "EUR", "KRW", 1000, 1_600_000),
        Trade(D2, "a", Kind.FX_BUY, "JPY", "EUR", 30_000, 200),
        Trade(D3, "a", Kind.FX_SELL, "JPY", "EUR", 15_000, 90),
        Trade(date(2026, 1, 8), "a", Kind.FX_SELL, "JPY", "KRW", 15_000, 140_000),
    ])  # fmt: skip
    assert out.pools["EUR"] == Pool(890, pytest.approx(1_440_000))  # type: ignore[arg-type]
    assert out.pools["JPY"] == Pool(0, pytest.approx(0))  # type: ignore[arg-type]
    assert out.totals.fx_gain == pytest.approx(-20_000)
    assert out.cash == {"KRW": -1_460_000, "EUR": 890, "JPY": 0}


def _same_day(*rows: Trade) -> list[Trade]:
    return [Trade(D2, t.account, t.kind, t.code, t.currency, t.quantity, t.amount, t.fee)
            for t in rows]  # fmt: skip


@pytest.mark.parametrize("euros", [EUROS, EUROS_OTHER_SIDE])
def test_on_one_day_the_base_buys_first_then_conversions_then_the_base_sells(
        euros: Trade) -> None:  # fmt: skip
    """The cash order (decided 2026-12-06 on #49): buy currency from the base, then a
    conversion between foreign currencies (either word), then sell currency to the base.
    Typed in the opposite order on one day, the rows still give #49's example."""
    rows = _same_day(BACK_TO_WON, euros, DOLLARS)
    out = calculate(rows)
    assert out.totals.fx_gain == pytest.approx(300_000)
    assert out.cash == {"KRW": 300_000, "USD": 0, "EUR": 0}


def test_in_a_dollar_base_the_won_and_the_euro_are_both_foreign() -> None:
    """Base USD: 1,300,000 KRW bought for 1,000 USD, typed below the conversion of them
    into 920 EUR on the same day, which is still counted after it: the euros cost the
    1,000 USD the won cost."""
    won = Trade(D2, "a", Kind.FX_BUY, "KRW", "USD", 1_300_000, 1000)
    euros = Trade(D2, "a", Kind.FX_BUY, "EUR", "KRW", 920, 1_300_000)
    out = calculate([euros, won], base="USD")
    assert out.pools["EUR"] == Pool(920, pytest.approx(1000))  # type: ignore[arg-type]
    assert out.cash == {"USD": -1000, "KRW": 0, "EUR": 920}


@pytest.mark.parametrize(("amount", "fee"), [(None, None), (5, 10), (10, 10)])
def test_a_conversion_that_receives_nothing_is_left_out(
        amount: float | None, fee: float | None) -> None:  # fmt: skip
    """As an exchange with the base whose foreign amount is not above zero: a Sell
    currency whose amount less its fee is not above zero would move a cost into a
    currency with nothing received."""
    sold = Trade(D2, "a", Kind.FX_SELL, "USD", "EUR", 1000, amount, fee)
    out = calculate([DOLLARS, sold])
    assert out.cash == {"KRW": -1_300_000, "USD": 1000}
    assert set(out.pools) == {"USD"}


def test_a_row_whose_code_is_its_currency_is_left_out() -> None:
    """`Buy currency · EUR · EUR` is no exchange: the sheet marks it red, and it moves
    nothing (#49)."""
    out = calculate([DOLLARS, Trade(D2, "a", Kind.FX_BUY, "EUR", " eur", 100, 100)])
    assert out.cash == {"KRW": -1_300_000, "USD": 1000}
    assert set(out.pools) == {"USD"}
