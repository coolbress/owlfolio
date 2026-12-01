"""The reference model over the sample trades: the 26 quantities the check sheet compares.

Each expected value was computed by the old prototype's `check.py` over the
same trades and is written out here, so a change in the model shows as a
changed number. The check sheet treats a difference under 0.5 as a match;
these assert to 1e-6.
"""

from __future__ import annotations

from datetime import date

import pytest

from owlfolio import sample
from owlfolio.reference import Position, calculate, currency_of
from owlfolio.trades import Kind, Trade

RESULT = calculate(sample.TRADES)


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("net_in", 25000000.0),
        ("realized", 227549.66666666686),
        ("income", 24806.77),
        ("tax", 2189.43),
        ("fx_gain", 11107.48742336547),
    ],
)
def test_totals(name: str, expected: float) -> None:
    assert getattr(RESULT.totals, name) == pytest.approx(expected, abs=1e-6)


@pytest.mark.parametrize(
    ("currency", "expected"),
    [("KRW", 7032220), ("USD", 279.1700000000003)],
)
def test_cash(currency: str, expected: float) -> None:
    assert RESULT.cash[currency] == pytest.approx(expected, abs=1e-6)


def test_cash_has_only_the_currencies_traded() -> None:
    assert sorted(RESULT.cash) == ["KRW", "USD"]


def test_dollar_pool_won_cost() -> None:
    assert RESULT.pools["USD"].basis_krw == pytest.approx(402027.75742336595, abs=1e-6)


# (code, quantity, cost in its currency, cost in won), in first-appearance order.
POSITIONS = [
    ("KRX:005930", 60, 4204380.0, 4204380.0),
    ("NASDAQ:AAPL", 15, 3466.4, 5022737.3),
    ("NASDAQ:NVDA", 10, 1213.2666666666669, 1759236.666666667),
    ("KRX:000660", 8, 1584240.0, 1584240.0),
    ("NYSEARCA:SCHD", 40, 1096.3, 1576479.4),
    ("NASDAQ:QQQ", 5, 2560.6, 3682142.8),
]


@pytest.mark.parametrize(("code", "quantity", "cost", "cost_krw"), POSITIONS)
def test_position(code: str, quantity: float, cost: float, cost_krw: float) -> None:
    held = RESULT.positions[code]
    assert held.quantity == pytest.approx(quantity, abs=1e-6)
    assert held.cost == pytest.approx(cost, abs=1e-6)
    assert held.cost_krw == pytest.approx(cost_krw, abs=1e-6)


def test_positions_keep_first_appearance_order() -> None:
    assert list(RESULT.positions) == [code for code, *_ in POSITIONS]


def test_twenty_six_quantities() -> None:
    """5 totals, 2 cash balances, 1 foreign pool and 3 per position."""
    pools = [cur for cur in RESULT.pools if cur != "KRW"]
    assert 5 + len(RESULT.cash) + len(pools) + 3 * len(RESULT.positions) == 26


def test_selling_everything_clears_the_cost() -> None:
    day = date(2026, 1, 1)
    result = calculate(
        [
            Trade(day, "a", Kind.BUY, "KRX:000001", quantity=2, price=100, fee=10),
            Trade(day, "a", Kind.SELL, "KRX:000001", quantity=2, price=150),
        ]
    )
    assert result.positions["KRX:000001"] == Position(0, 0.0, 0.0)
    assert result.totals.realized == pytest.approx(300 - 210)


def test_a_split_adds_quantity_and_keeps_cost() -> None:
    day = date(2026, 1, 1)
    result = calculate(
        [
            Trade(day, "a", Kind.BUY, "KRX:000001", quantity=1, price=100),
            Trade(day, "a", Kind.SPLIT, "KRX:000001", quantity=9),
        ]
    )
    assert result.positions["KRX:000001"] == Position(10, 100.0, 100.0)
    assert result.cash["KRW"] == -100


def test_a_foreign_trade_without_rate_uses_the_pool_average() -> None:
    day = date(2026, 1, 1)
    result = calculate(
        [
            Trade(day, "a", Kind.FX_BUY, currency="USD", quantity=10, price=1400),
            Trade(day, "a", Kind.FX_BUY, currency="USD", quantity=10, price=1500),
            Trade(day, "a", Kind.BUY, "NASDAQ:X", quantity=1, price=4),
        ]
    )
    assert result.positions["NASDAQ:X"].cost_krw == pytest.approx(4 * 1450)
    pool = result.pools["USD"]
    assert pool.units == 16
    assert pool.basis_krw == pytest.approx(16 * 1450)


def test_a_foreign_trade_with_no_rate_and_no_currency_held_is_refused() -> None:
    trade = Trade(date(2026, 1, 1), "a", Kind.BUY, "NASDAQ:X", quantity=1, price=4)
    with pytest.raises(ValueError, match="today's rate"):
        calculate([trade])


@pytest.mark.parametrize(
    ("trade", "currency"),
    [
        (Trade(date(2026, 1, 1), "a", Kind.BUY, "KOSDAQ:123456"), "KRW"),
        (Trade(date(2026, 1, 1), "a", Kind.BUY, "NYSE:X", currency="EUR"), "USD"),
        (Trade(date(2026, 1, 1), "a", Kind.DEPOSIT, currency="JPY"), "JPY"),
        (Trade(date(2026, 1, 1), "a", Kind.FX_BUY), "USD"),
        (Trade(date(2026, 1, 1), "a", Kind.DEPOSIT), "KRW"),
    ],
)
def test_currency_of(trade: Trade, currency: str) -> None:
    assert currency_of(trade) == currency
