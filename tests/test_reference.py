"""The reference model over the sample trades: the 26 quantities the check sheet compares.

Each expected value was computed by the old prototype's `check.py` over the
same trades and is written out here, so a change in the model shows as a
changed number. The check sheet treats a difference under 0.5 as a match;
these assert to 1e-6.
"""

from __future__ import annotations

import hashlib
from datetime import date

import pytest

from owlfolio import sample
from owlfolio.reference import Position, Result, calculate, currency_of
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


def quantities(result: Result) -> dict[str, float]:
    """The 26 quantities the check sheet compares, by name."""
    out = {f"totals.{name}": getattr(result.totals, name) for name in TOTALS}
    out |= {f"cash.{cur}": amount for cur, amount in result.cash.items()}
    out |= {f"pool.{cur}": p.basis_krw for cur, p in result.pools.items() if cur != "KRW"}
    for code, held in result.positions.items():
        out |= {f"{code}.quantity": held.quantity, f"{code}.cost": held.cost,
                f"{code}.cost_krw": held.cost_krw}  # fmt: skip
    return out


TOTALS = ("net_in", "realized", "income", "tax", "fx_gain")


@pytest.mark.parametrize("seed", [1, 2, 3, 4])
def test_the_sample_in_any_row_order_gives_the_same_quantities(seed: int) -> None:
    rows = sample.rows(shuffle=seed)
    assert rows != sample.TRADES
    written = quantities(RESULT)
    shuffled = quantities(calculate(rows))
    assert len(written) == 26
    assert shuffled == pytest.approx(written, abs=1e-6)


def test_a_buy_typed_below_later_trades_counts_on_its_date() -> None:
    code = "KRX:000001"
    buy_march = Trade(date(2026, 3, 1), "a", Kind.BUY, code, quantity=10, price=100)
    buy_june = Trade(date(2026, 6, 1), "a", Kind.BUY, code, quantity=10, price=200)
    sell_may = Trade(date(2026, 5, 1), "a", Kind.SELL, code, quantity=5, price=300)
    typed = calculate([sell_may, buy_june, buy_march])
    # In date order: hold 10 at 100, sell 5 (gain 5 * 200), then buy 10 at 200.
    assert typed.totals.realized == pytest.approx(1000)
    assert typed.positions[code] == Position(15, 2500.0, 2500.0)


def test_on_one_day_the_row_typed_first_counts_first() -> None:
    day, code = date(2026, 1, 1), "KRX:000001"
    buy = Trade(day, "a", Kind.BUY, code, quantity=2, price=100)
    sell = Trade(day, "a", Kind.SELL, code, quantity=2, price=150)
    later = Trade(date(2025, 12, 1), "a", Kind.BUY, code, quantity=2, price=50)
    # The sale sells the 4 held, half of the cost (100 + 200) out.
    assert calculate([buy, sell, later]).totals.realized == pytest.approx(300 - 150)
    # Typed the other way round, the sale comes first and sells the 2 held at 50.
    assert calculate([sell, buy, later]).totals.realized == pytest.approx(300 - 100)


class Draws:
    """Repeatable draws from a seed, by hashing: the same seed, the same trade lists."""

    def __init__(self, seed: int) -> None:
        self.seed, self.count = seed, 0

    def randrange(self, start: int, stop: int | None = None) -> int:
        low, high = (0, start) if stop is None else (start, stop)
        self.count += 1
        digest = hashlib.sha256(f"{self.seed}:{self.count}".encode()).digest()
        return low + int.from_bytes(digest[:8]) % (high - low)

    def choice[T](self, items: list[T]) -> T:
        return items[self.randrange(len(items))]

    def random(self) -> float:
        return self.randrange(10**6) / 10**6

    def shuffle[T](self, items: list[T]) -> None:
        keys = [self.randrange(2**62) for _ in items]
        items[:] = [item for _, item in sorted(zip(keys, items, strict=True), key=lambda p: p[0])]


def _generated(rng: Draws) -> list[Trade]:
    """A random trade list over several codes and dollars, with many same-day rows."""
    days = [date(2026, 1, 1 + rng.randrange(28)) for _ in range(rng.randrange(1, 25))]
    out = [Trade(date(2025, 12, 31), "a", Kind.FX_BUY, currency="USD",
                 quantity=10**6, price=1400)]  # enough dollars never to run out  # fmt: skip
    for day in days:
        code = rng.choice(["KRX:000001", "KRX:000002", "NASDAQ:X"])
        kind = rng.choice([Kind.BUY, Kind.BUY, Kind.SELL, Kind.SPLIT, Kind.DIVIDEND,
                           Kind.FX_BUY, Kind.FX_SELL, Kind.DEPOSIT])  # fmt: skip
        if kind is Kind.SELL:
            # Sales come after every buy, in February.
            day = date(2026, 2, 1 + rng.randrange(27))
        # Sales up to 59 shares against 20 seeded: many sell out and start a new epoch.
        qty = rng.randrange(1, 60 if kind is Kind.SELL else 10)
        price = rng.randrange(1, 500)
        if kind in (Kind.FX_BUY, Kind.FX_SELL, Kind.DEPOSIT):
            out.append(Trade(day, "a", kind, currency="USD", quantity=qty, price=1300 + price))
            continue
        rate = None if rng.random() < 0.5 else 1300 + price
        out.append(Trade(day, "a", kind, code, quantity=qty, price=price, fee=1, rate=rate))
    # Each code is bought once before anything else happens to it.
    seed = [Trade(date(2025, 12, 31), "a", Kind.BUY, c, quantity=20, price=10, rate=1400)
            for c in ("KRX:000001", "KRX:000002", "NASDAQ:X")]  # fmt: skip
    return seed + out


def _shuffle_keeping_same_day_order(rng: Draws, trades: list[Trade]) -> list[Trade]:
    """Rows in a random order, rows of one date still in their relative order."""
    by_day: dict[date, list[Trade]] = {}
    for trade in trades:
        by_day.setdefault(trade.day, []).append(trade)
    slots = [day for day in by_day for _ in by_day[day]]
    rng.shuffle(slots)
    return [by_day[day].pop(0) for day in slots]


@pytest.mark.parametrize("seed", range(200))
def test_the_result_does_not_depend_on_row_order(seed: int) -> None:
    rng = Draws(seed)
    trades = _generated(rng)
    shuffled = _shuffle_keeping_same_day_order(rng, trades)
    assert quantities(calculate(shuffled)) == pytest.approx(
        quantities(calculate(trades)), rel=1e-9, abs=1e-6
    )
