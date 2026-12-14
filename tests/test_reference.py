"""The reference model over the sample trades: the 26 quantities the check sheet compares.

Each expected value was computed by the old prototype's `check.py` over the
same trades and is written out here, so a change in the model shows as a
changed number. The check sheet treats a difference under 0.5 as a match;
these assert to 1e-6.
"""

from __future__ import annotations

import hashlib
from dataclasses import replace
from datetime import date

import pytest

from owlfolio import sample
from owlfolio.reference import Pool, Position, Result, calculate, currency_of
from owlfolio.trades import Kind, Trade

RESULT = calculate(sample.TRADES)


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("net_in", 25000000.0),
        # No row holds a rate: a dollar row is valued at the dollars' average cost, and
        # only the dollars sold for won book an FX gain (#47).
        ("realized", 227687.60647788737),
        ("income", 24886.475687492337),
        ("tax", 2203.4957095574714),
        ("fx_gain", 10903.362889715238),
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
    assert RESULT.pools["USD"].basis_krw == pytest.approx(402058.7563641567, abs=1e-6)


# (code, quantity, cost in its currency, cost in won), in first-appearance order.
POSITIONS = [
    ("KRX:005930", 60, 4204380.0, 4204380.0),
    ("NASDAQ:AAPL", 15, 3466.4, 5014699.237527071),
    ("NASDAQ:NVDA", 10, 1213.2666666666669, 1759236.666666667),
    ("KRX:000660", 8, 1584240.0, 1584240.0),
    ("NYSEARCA:SCHD", 40, 1096.3, 1578883.8865280102),
    ("NASDAQ:QQQ", 5, 2560.6, 3687758.89796919),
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
            Trade(day, "a", Kind.BUY, "KRX:000001", quantity=2, amount=200, fee=10),
            Trade(day, "a", Kind.SELL, "KRX:000001", quantity=2, amount=300),
        ]
    )
    assert result.positions["KRX:000001"] == Position(0, 0.0, 0.0)
    assert result.totals.realized == pytest.approx(300 - 210)


def test_selling_a_code_never_bought_counts_the_whole_sale_as_gain() -> None:
    day, code = date(2026, 1, 1), "KRX:000001"
    result = calculate([Trade(day, "a", Kind.SELL, code, quantity=5, amount=500, fee=10)])
    assert result.positions[code] == Position(-5, 0.0, 0.0)
    assert result.totals.realized == 490
    assert result.cash["KRW"] == 490


def test_a_sale_while_short_takes_out_all_the_cost() -> None:
    day, code = date(2026, 1, 1), "KRX:000001"
    result = calculate(
        [
            Trade(day, "a", Kind.SELL, code, quantity=5, amount=500),
            Trade(day, "a", Kind.BUY, code, quantity=3, amount=300),
            Trade(day, "a", Kind.SELL, code, quantity=1, amount=100),
        ]
    )
    # Held -2 before the second sale: the sheet treats it as selling everything held.
    assert result.positions[code] == Position(-3, 0.0, 0.0)
    assert result.totals.realized == 500 + (100 - 300)


def test_a_code_is_only_trimmed_and_upper_cased() -> None:
    """#35: no exchange is added, so a bare six-digit code is not the KRX code."""
    day = date(2026, 1, 1)
    result = calculate(
        [
            Trade(day, "a", Kind.BUY, " 005930 ", currency="KRW", quantity=2, amount=200),
            Trade(day, "a", Kind.BUY, " krx:005930 ", quantity=1, amount=400),
        ]
    )
    assert result.positions == {
        "005930": Position(2, 200.0, 200.0),
        "KRX:005930": Position(1, 400.0, 400.0),
    }
    assert result.cash == {"KRW": -600}


def test_a_currency_written_on_any_row_of_a_code_holds_for_all_its_rows() -> None:
    day, code = date(2026, 1, 1), "NYSE:X"
    result = calculate(
        [
            Trade(day, "a", Kind.BUY, code, currency="USD", quantity=2, amount=200),
            Trade(day, "a", Kind.SELL, code, quantity=1, amount=150),
            Trade(day, "a", Kind.DIVIDEND, code, currency="KRW", amount=7),
        ]
    )
    # The bottom row written wins: every row of NYSE:X is in won, so no rate is needed.
    assert result.positions[code] == Position(1, 100.0, 100.0)
    assert result.cash == {"KRW": -200 + 150 + 7}
    assert result.totals.realized == 50


def test_a_withdrawal_lowers_net_deposits_and_cash() -> None:
    day = date(2026, 1, 1)
    result = calculate(
        [
            Trade(day, "a", Kind.DEPOSIT, amount=1000),
            Trade(day, "a", Kind.WITHDRAWAL, amount=300),
        ]
    )
    assert result.totals.net_in == 700
    assert result.cash["KRW"] == 700


def _short(*before: Trade, today: dict[str, float] | None = None) -> Result:
    """`before`, then 10 shares bought for 1,850 USD, no fee."""
    buy = Trade(date(2026, 1, 9), "a", Kind.BUY, "NASDAQ:AAPL", "USD", 10, 1850)
    return calculate([*before, buy], today=today)


HELD = Trade(date(2026, 1, 1), "a", Kind.FX_BUY, "USD", "KRW", 1000, 1300000)


def test_a_buy_beyond_the_dollars_held_converts_the_shortfall_at_todays_rate() -> None:
    """#47's worked example: the 1,000 USD held leave at their cost, 1,300,000, with no
    gain; the 850 short are converted from the won at today's 1,450 (1,232,500)."""
    out = _short(HELD, today={"USD": 1450})
    assert out.positions["NASDAQ:AAPL"].cost_krw == pytest.approx(2532500)
    assert out.totals.fx_gain == pytest.approx(0)
    assert out.cash == {"USD": 0, "KRW": -1300000 - 1232500}
    assert out.pools["USD"] == Pool(0, pytest.approx(0, abs=1e-6))  # type: ignore[arg-type]


def test_a_shortfall_depends_on_todays_rate() -> None:
    with pytest.raises(ValueError, match="today's rate"):
        _short(HELD)


def test_a_buy_with_a_currency_below_zero_converts_what_brings_it_back_to_zero() -> None:
    """1,500 USD withdrawn with 1,000 held leave 500 owed at a cost of -650,000; a buy of
    1,850 then converts 2,350 at 1,450: the stock costs 2,350 x 1,450 - 650,000."""
    out = _short(HELD, Trade(date(2026, 1, 2), "a", Kind.WITHDRAWAL, None, "USD", amount=1500),
                 today={"USD": 1450})  # fmt: skip
    assert out.positions["NASDAQ:AAPL"].cost_krw == pytest.approx(2350 * 1450 - 650000)
    assert out.cash["USD"] == 0
    assert out.pools["USD"] == Pool(0, pytest.approx(0, abs=1e-6))  # type: ignore[arg-type]


def _overdraw(last: Trade) -> Result:
    """1,000 USD held at an average 1,300 (cost 1,300,000), then `last`."""
    first = Trade(date(2026, 1, 1), "a", Kind.FX_BUY, "USD", quantity=1000, amount=1300000)
    return calculate([first, last])


def test_a_withdrawal_beyond_the_pool_carries_a_cost_equal_to_its_value() -> None:
    """#47: 1,500 USD withdrawn with 1,000 held. All of it leaves at the average 1,300:
    the 1,000 with their cost, the 500 beyond at their value; the pool owes 500 at 1,300."""
    out = _overdraw(Trade(date(2026, 1, 2), "a", Kind.WITHDRAWAL, None, "USD", amount=1500))
    assert out.totals.net_in == pytest.approx(-1500 * 1300)
    assert out.totals.fx_gain == pytest.approx(0)
    assert out.pools["USD"] == Pool(-500, pytest.approx(-500 * 1300))  # type: ignore[arg-type]


def test_a_currency_sold_beyond_the_pool_books_a_gain_on_the_part_held_only() -> None:
    """#47: 1,500 USD sold for 2,100,000 (1,400 each) with 1,000 held at 1,300. The 1,000
    held book 1,000 x (1,400 - 1,300); the 500 beyond leave at their value, 1,400 each."""
    out = _overdraw(Trade(date(2026, 1, 2), "a", Kind.FX_SELL, "USD", quantity=1500,
                          amount=2100000))  # fmt: skip
    assert out.totals.fx_gain == pytest.approx(100000)
    assert out.pools["USD"] == Pool(-500, pytest.approx(-500 * 1400))  # type: ignore[arg-type]
    assert out.cash == {"USD": -500, "KRW": -1300000 + 2100000}


def test_cents_spent_to_the_last_cent_leave_an_empty_pool() -> None:
    """100.30 - 50.10 - 50.20 is 7e-15 short of zero in floating point; within `DUST` of
    zero it is zero, here as on the sheet, so nothing is beyond the pool."""
    day = date(2026, 1, 1)
    out = calculate([
        Trade(day, "a", Kind.FX_BUY, "USD", quantity=100.30, amount=140420),
        Trade(day, "a", Kind.WITHDRAWAL, None, "USD", amount=50.10),
        Trade(day, "a", Kind.WITHDRAWAL, None, "USD", amount=50.20),
    ])  # fmt: skip
    assert out.pools["USD"].units == 0
    assert out.pools["USD"].basis_krw == pytest.approx(0, abs=1e-6)


def test_a_currency_bought_into_a_pool_below_zero_adds_its_cost_to_what_is_owed() -> None:
    """After the sale above, 1,000 USD bought for 1,450,000: 500 held at a cost of
    1,450,000 - 700,000. No gain is booked until money leaves again."""
    first, sold = (Trade(date(2026, 1, 1), "a", Kind.FX_BUY, "USD", quantity=1000,
                         amount=1300000),
                   Trade(date(2026, 1, 2), "a", Kind.FX_SELL, "USD", quantity=1500,
                         amount=2100000))  # fmt: skip
    again = Trade(date(2026, 1, 3), "a", Kind.FX_BUY, "USD", quantity=1000, amount=1450000)
    out = calculate([first, sold, again])
    assert out.totals.fx_gain == pytest.approx(100000)
    assert out.pools["USD"] == Pool(500, pytest.approx(750000))  # type: ignore[arg-type]


def test_a_currency_bought_holds_the_money_paid_as_its_cost() -> None:
    """#47's example: Buy currency · USD · KRW · 1,000 · 1,300,000, a fee of 2,000."""
    trade = Trade(date(2026, 1, 1), "a", Kind.FX_BUY, "USD", "KRW", 1000, 1300000, 2000)
    result = calculate([trade])
    assert result.pools["USD"] == Pool(1000, 1302000.0)
    assert result.cash == {"USD": 1000, "KRW": -1302000}


def test_a_split_adds_quantity_and_keeps_cost() -> None:
    day = date(2026, 1, 1)
    result = calculate(
        [
            Trade(day, "a", Kind.BUY, "KRX:000001", quantity=1, amount=100),
            Trade(day, "a", Kind.SPLIT, "KRX:000001", quantity=9),
        ]
    )
    assert result.positions["KRX:000001"] == Position(10, 100.0, 100.0)
    assert result.cash["KRW"] == -100


def test_a_foreign_split_needs_no_rate() -> None:
    day = date(2026, 1, 1)
    result = calculate(
        [
            Trade(day, "a", Kind.FX_BUY, "USD", quantity=10, amount=15000),
            Trade(day, "a", Kind.BUY, "NASDAQ:X", quantity=1, amount=4),
            Trade(day, "a", Kind.SPLIT, "NASDAQ:X", quantity=3),
        ]
    )
    assert result.positions["NASDAQ:X"] == Position(4, 4.0, 6000.0)
    assert result.cash["USD"] == 6


def test_money_spent_carries_its_cost_and_the_gain_waits_for_the_sale() -> None:
    """#47: 1,300,000 won buy 1,000 dollars; 500 are spent on a stock, at their cost and
    with no FX gain; the other 500 are sold for 750,000 won, which books the gain."""
    day = date(2026, 1, 1)
    trades = [Trade(day, "a", Kind.FX_BUY, "USD", "KRW", 1000, 1300000),
              Trade(day, "a", Kind.BUY, "NASDAQ:X", None, 2, 500)]  # fmt: skip
    spent = calculate(trades)
    assert spent.positions["NASDAQ:X"].cost_krw == pytest.approx(650000)
    assert spent.totals.fx_gain == 0
    sold = calculate([*trades, Trade(day, "a", Kind.FX_SELL, "USD", "KRW", 500, 750000)])
    assert sold.totals.fx_gain == pytest.approx(750000 - 650000)
    assert sold.pools["USD"].units == 0
    assert sold.pools["USD"].basis_krw == pytest.approx(0)


def test_a_foreign_trade_without_rate_uses_the_pool_average() -> None:
    day = date(2026, 1, 1)
    result = calculate(
        [
            Trade(day, "a", Kind.FX_BUY, "USD", quantity=10, amount=14000),
            Trade(day, "a", Kind.FX_BUY, "USD", "KRW", quantity=10, amount=15000),
            Trade(day, "a", Kind.BUY, "NASDAQ:X", quantity=1, amount=4),
        ]
    )
    assert result.positions["NASDAQ:X"].cost_krw == pytest.approx(4 * 1450)
    pool = result.pools["USD"]
    assert pool.units == 16
    assert pool.basis_krw == pytest.approx(16 * 1450)


def test_a_foreign_trade_with_no_rate_and_no_currency_held_is_refused() -> None:
    trade = Trade(date(2026, 1, 1), "a", Kind.BUY, "NASDAQ:X", quantity=1, amount=4)
    with pytest.raises(ValueError, match="today's rate"):
        calculate([trade])


@pytest.mark.parametrize(
    ("trade", "currency"),
    [
        (Trade(date(2026, 1, 1), "a", Kind.BUY, "KOSDAQ:123456"), "KRW"),
        (Trade(date(2026, 1, 1), "a", Kind.BUY, "NYSE:X"), "USD"),
        (Trade(date(2026, 1, 1), "a", Kind.BUY, "NYSE:X", currency="EUR"), "EUR"),
        (Trade(date(2026, 1, 1), "a", Kind.DEPOSIT, currency="JPY"), "JPY"),
        (Trade(date(2026, 1, 1), "a", Kind.FX_BUY), None),  # no longer the dollar (#38)
        # An exchange's currency is its code; its money must be the base (#47, #49).
        (Trade(date(2026, 1, 1), "a", Kind.FX_BUY, " usd", " krw", 1), "USD"),
        (Trade(date(2026, 1, 1), "a", Kind.FX_SELL, "EUR", None, 1), "EUR"),
        (Trade(date(2026, 1, 1), "a", Kind.FX_SELL, "EUR", None, 0), None),
        (Trade(date(2026, 1, 1), "a", Kind.FX_BUY, "EUR", "USD", 1), "EUR"),
        (Trade(date(2026, 1, 1), "a", Kind.FX_BUY, "EUR", " eur", 1), None),
        (Trade(date(2026, 1, 1), "a", Kind.FX_BUY, "KRW", None, 1), None),
        (Trade(date(2026, 1, 1), "a", Kind.FX_BUY, "NASDAQ:X", None, 1), None),
        (Trade(date(2026, 1, 1), "a", Kind.DEPOSIT), "KRW"),
        (Trade(date(2026, 1, 1), "a", Kind.BUY, "TYO:7203"), "JPY"),
        (Trade(date(2026, 1, 1), "a", Kind.BUY, "LON:VOD"), None),
    ],
)
def test_currency_of(trade: Trade, currency: str | None) -> None:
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
    buy_march = Trade(date(2026, 3, 1), "a", Kind.BUY, code, quantity=10, amount=1000)
    buy_june = Trade(date(2026, 6, 1), "a", Kind.BUY, code, quantity=10, amount=2000)
    sell_may = Trade(date(2026, 5, 1), "a", Kind.SELL, code, quantity=5, amount=1500)
    typed = calculate([sell_may, buy_june, buy_march])
    # In date order: hold 10 at 100, sell 5 (gain 5 * 200), then buy 10 at 200.
    assert typed.totals.realized == pytest.approx(1000)
    assert typed.positions[code] == Position(15, 2500.0, 2500.0)


def test_on_one_day_a_buy_counts_before_a_sale_unless_numbered() -> None:
    """Was "the row typed first counts first"; since #47 piece 11a the holdings count a
    day's buys before its sales whatever the rows' places, and an Order number decides."""
    day, code = date(2026, 1, 1), "KRX:000001"
    buy = Trade(day, "a", Kind.BUY, code, quantity=2, amount=200)
    sell = Trade(day, "a", Kind.SELL, code, quantity=2, amount=300)
    later = Trade(date(2025, 12, 1), "a", Kind.BUY, code, quantity=2, amount=100)
    # The sale sells the 4 held, half of the cost (100 + 200) out, in either row order.
    for rows in ([buy, sell, later], [sell, buy, later]):
        assert calculate(rows).totals.realized == pytest.approx(300 - 150)
    # Numbered sale first: it sells the 2 held at 50.
    numbered = [replace(sell, order=1), replace(buy, order=2), later]
    assert calculate(numbered).totals.realized == pytest.approx(300 - 100)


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
    # Enough dollars and euros never to run out.
    out = [
        Trade(date(2025, 12, 31), "a", Kind.FX_BUY, "USD", quantity=10**6, amount=1400 * 10**6),
        Trade(date(2025, 12, 31), "a", Kind.FX_BUY, "EUR", quantity=10**6, amount=1500 * 10**6),
    ]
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
        if kind is Kind.DEPOSIT:
            out.append(Trade(day, "a", kind, currency="USD", amount=1300 + price))
            continue
        if kind in (Kind.FX_BUY, Kind.FX_SELL):  # the won paid or received (#47)
            out.append(Trade(day, "a", kind, "USD", quantity=qty, amount=qty * (1300 + price)))
            # Half the time also a conversion between the dollars and the euros (#49),
            # written from either side.
            if rng.randrange(2):
                code, money = rng.choice([("EUR", "USD"), ("USD", "EUR")])
                out.append(Trade(day, "a", kind, code, money, qty, qty + price % 7))
            continue
        amount = qty * price if kind in (Kind.BUY, Kind.SELL) else price  # a total (#47)
        out.append(Trade(day, "a", kind, code, quantity=qty, amount=amount, fee=1))
    # Each code is bought once before anything else happens to it, after the dollars that
    # value a dollar stock's buy (#47: no row holds a rate).
    seed = [Trade(date(2025, 12, 31), "a", Kind.BUY, c, quantity=20, amount=200)
            for c in ("KRX:000001", "KRX:000002", "NASDAQ:X")]  # fmt: skip
    return out[:2] + seed + out[2:]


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


def test_a_share_quantity_below_dust_stays_in_its_account() -> None:
    """The sheet adds up an account's shares without a DUST, so 0.0005 of a share is held
    there and has its share of the cost (#426); only cash is zero below DUST."""
    out = calculate([
        Trade(date(2026, 1, 1), "a", Kind.DEPOSIT, amount=1000000),
        Trade(date(2026, 1, 2), "a", Kind.BUY, "NYSE:BRK.A", "KRW", 0.0005, 500000),
    ])  # fmt: skip
    assert out.positions["NYSE:BRK.A"].quantity == 0.0005
    assert out.accounts["a"].quantity["NYSE:BRK.A"] == 0.0005
    assert out.account_cost("a", "NYSE:BRK.A") == pytest.approx(500000)


def test_a_pool_spent_to_nothing_leaves_no_cost_behind() -> None:
    """USD 100 bought, 99.9995 spent: 0.0005 is below DUST, so the pool is empty and the
    cost left with it goes to the FX result, not into the next purchase (#426)."""
    out = calculate([
        Trade(date(2026, 1, 1), "a", Kind.FX_BUY, "USD", quantity=100, amount=140000),
        Trade(date(2026, 1, 2), "a", Kind.WITHDRAWAL, None, "USD", amount=99.9995),
        Trade(date(2026, 1, 3), "a", Kind.FX_BUY, "USD", quantity=100, amount=140000),
    ])  # fmt: skip
    assert out.pools["USD"].basis_krw == pytest.approx(140000)
    assert out.totals.fx_gain == pytest.approx(-0.7, abs=0.01)
