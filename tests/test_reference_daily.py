"""The reference model of total assets on past days (#50). Amounts are worked by hand."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

import pytest

from owlfolio import sample
from owlfolio.reference import calculate
from owlfolio.reference_daily import Daily, DayAssets, Manual, Now, daily_assets, returns
from owlfolio.trades import Kind, Trade

STOCK = "KRX:005930"


def _day(n: int) -> date:
    return date(2026, 1, n)


def _won(n: int, kind: Kind, amount: float | None, code: str | None = None,
         quantity: float | None = None) -> Trade:  # fmt: skip
    return Trade(_day(n), "A", kind, code, "KRW", quantity, amount)


#: A million won in on the 1st, half of it spent on ten shares on the 2nd.
IN = _won(1, Kind.DEPOSIT, 1_000_000)
BUY = _won(2, Kind.BUY, 500_000, STOCK, 10)
CLOSES = {STOCK: {_day(2): 51_000.0, _day(5): 52_000.0}}


def _totals(out: Daily) -> list[float]:
    return [row.total for row in out.rows]


def test_a_day_is_cash_and_shares_at_the_last_close_on_or_before_it() -> None:
    out = daily_assets([IN, BUY], [_day(1), _day(2), _day(4), _day(5), _day(28)], CLOSES)
    # The 4th has no close: the 2nd's holds, and the 5th's with no limit of days.
    assert _totals(out) == [1_000_000, 1_010_000, 1_010_000, 1_020_000, 1_020_000]
    assert {row.net_in for row in out.rows} == {1_000_000}
    assert {row.by_hand for row in out.rows} == {0}


def test_foreign_shares_and_cash_are_worth_the_days_rate() -> None:
    trades = [
        Trade(_day(2), "A", Kind.FX_BUY, "USD", None, 1000, 1_200_000),
        Trade(_day(2), "A", Kind.BUY, "AAPL", "USD", 2, 400),
    ]
    rates = {"USD": {_day(2): 1200.0, _day(5): 1400.0}}
    out = daily_assets(trades, [_day(2), _day(5)], {"AAPL": {_day(2): 200.0}}, rates)
    # 600 dollars of cash and 400 of shares, less the won the exchange took.
    assert _totals(out) == [0, 200_000]


def _split(n: int, quantity: float, account: str = "A") -> Trade:
    return Trade(_day(n), account, Kind.SPLIT, STOCK, None, quantity)


TEN = _won(2, Kind.BUY, 10_000, STOCK, 10)


@pytest.mark.parametrize(
    ("trades", "shares"),
    [
        ([TEN, _split(10, 90)], 100),
        ([TEN, _split(10, 90), _split(20, -50)], 50),  # then two into one
        ([TEN, replace(TEN, account="B"), _split(10, 90), _split(10, 90, "B")], 200),
        # A split is made before the market opens, whatever the day's rows are numbered.
        *(([TEN, replace(TEN, day=_day(10), kind=kind, quantity=n, order=1), _split(10, 90)], 100)
          for kind, n in ((Kind.BUY, 100), (Kind.SELL, 5), (Kind.SELL, 50))),
        ([replace(TEN, kind=Kind.SELL), _split(10, -90)], -100),  # more sold than bought
    ],
)  # fmt: skip
def test_a_holding_before_a_split_is_counted_in_todays_shares(
    trades: list[Trade], shares: float
) -> None:
    """Decided 2026-12-13: Google's past closes are split-adjusted."""
    out = daily_assets(trades, [_day(9)], {STOCK: {_day(2): 115.0}})
    assert _totals(out) == [pytest.approx(shares * 115)]


def test_a_manual_price_counts_from_its_date_and_before_it_the_close_else_the_cost() -> None:
    days = [_day(2), _day(5), _day(9)]
    typed = {STOCK: Manual(60_000, _day(9))}
    quoted = daily_assets([IN, BUY], days, CLOSES, manual=typed)
    assert _totals(quoted) == [1_010_000, 1_020_000, 1_100_000]
    assert [row.by_hand for row in quoted.rows] == [0, 0, 600_000]
    unquoted = daily_assets([IN, BUY], days, {}, manual=typed)
    assert _totals(unquoted) == [1_000_000, 1_000_000, 1_100_000]
    assert [row.by_hand for row in unquoted.rows] == [500_000, 500_000, 600_000]
    assert unquoted.rows[2].hand_share == pytest.approx(600_000 / 1_100_000)
    undated = daily_assets([IN, BUY], days, CLOSES, manual={STOCK: Manual(60_000)})
    assert _totals(undated) == [1_010_000, 1_020_000, 1_020_000]  # it never counts


def test_today_is_valued_as_the_days_before_at_the_quote_and_rate_of_now() -> None:
    """Decided 2026-12-13: another way on the last row alone would make its return wrong."""
    unquoted, past = "KRX:000001", "KRX:000002"
    trades = [IN, BUY, _won(2, Kind.BUY, 1000, unquoted, 1), _won(2, Kind.BUY, 2000, past, 1)]
    closes = {**CLOSES, past: {_day(2): 9000.0}}
    now = Now(_day(9), {STOCK: 53_000.0, unquoted: 7.0, past: 9500.0})
    typed = {unquoted: Manual(5000)}  # with no day
    out = daily_assets(trades, [_day(8), _day(9)], closes, manual=typed, now=now, slots=2)
    # STOCK moves with its quote; no past close, or no slot, is at cost today too.
    assert _totals(out) == [497_000 + 520_000 + 3000, 497_000 + 530_000 + 3000]
    assert [row.by_hand for row in out.rows] == [3000, 3000]
    # A quote that cannot be read leaves the last close, and so does a typed price with no
    # day: Google is not asked for the quote of a code with one.
    undated = {STOCK: Manual(1)}
    for quotes, typed in (({}, {}), (now.quotes, undated)):
        out = daily_assets(
            trades, [_day(9)], closes, manual=typed, now=Now(_day(9), quotes), slots=2
        )
        assert _totals(out) == [497_000 + 520_000 + 3000]


def test_todays_rate_is_the_one_of_now_else_the_last_past_one() -> None:
    trades = [Trade(_day(2), "A", Kind.FX_BUY, "USD", None, 100, 130_000)]
    past = {"USD": {_day(2): 1300.0}}
    for now, total in ((Now(_day(9), rates={"USD": 1400.0}), 10_000), (Now(_day(9)), 0)):
        out = daily_assets(trades, [_day(8), _day(9)], {}, past, today={"USD": 1.0}, now=now)
        assert _totals(out) == [0, total]


def test_past_the_slots_the_codes_held_now_come_first_and_the_rest_count_at_cost() -> None:
    sold, held, other = "KRX:000001", "KRX:000002", "KRX:000003"
    trades = [
        IN,
        _won(2, Kind.BUY, 100_000, sold, 1),
        _won(2, Kind.BUY, 100_000, held, 1),
        _won(3, Kind.BUY, 100_000, other, 1),
        _won(9, Kind.SELL, 150_000, sold, 1),
    ]
    closes = {code: {_day(2): 120_000.0} for code in (sold, held, other)}
    out = daily_assets(trades, [_day(5)], closes, slots=2)
    assert out.without_slot == [sold]
    assert _totals(out) == [700_000 + 100_000 + 120_000 + 120_000]
    assert out.rows[0].by_hand == 100_000
    # A code sold before the period takes no slot from one held in it.
    assert daily_assets(trades, [_day(9)], closes, slots=2).without_slot == []
    # One at its typed price on every day is not at cost, so the warning does not name it.
    typed = {sold: Manual(130_000, _day(1))}
    out = daily_assets(trades, [_day(5)], closes, manual=typed, slots=2)
    assert (out.without_slot, out.rows[0].by_hand) == ([], 130_000)


def test_a_rounding_remainder_is_not_a_holding() -> None:
    parts, held = "KRX:000001", "KRX:000002"
    bought = [_won(2, Kind.BUY, 100, parts, n) for n in (0.1, 0.2)]
    trades = [*bought, _won(3, Kind.BUY, 100, held, 1), _won(9, Kind.SELL, 300, parts, 0.3)]
    assert daily_assets(trades, [_day(5)], {}, slots=1).without_slot == [parts]


def test_without_tracked_cash_only_the_holdings_count() -> None:
    """No deposit and no bought currency: buys and sales stand in for money in and out."""
    trades = [BUY, _won(5, Kind.SELL, 104_000, STOCK, 2), _won(6, Kind.DIVIDEND, 1000, STOCK)]
    out = daily_assets(trades, [_day(2), _day(5), _day(6)], CLOSES)
    assert _totals(out) == [510_000, 416_000, 416_000]
    assert [row.net_in for row in out.rows] == [500_000, 396_000, 395_000]
    # A deposit on a later day tracks cash on every day, as the sheet does.
    later = daily_assets([*trades, _won(9, Kind.DEPOSIT, 1)], [_day(2)], CLOSES)
    assert _totals(later) == [10_000]


def _rows(*days: tuple[float, float, float]) -> list[DayAssets]:
    """One row a day from the 2nd: the total at its end, money put in, money taken out."""
    return [DayAssets(_day(2 + i), total, 0, 0, put_in, out)
            for i, (total, put_in, out) in enumerate(days)]  # fmt: skip


@pytest.mark.parametrize(
    ("days", "last"),
    [
        ([(1_020_000, 1_000_000, 0)], 0.02),  # the first day, from nothing
        ([(10_000, 10_000, 0), (4_959_900, 5_000_000, 0)], -0.01),
        ([(1_000_000, 1_000_000, 0), (500_000, 0, 500_000)], 0),
        # In and out on one day are not netted: 2,100 over 2,000, not 1,100 over 1,000.
        ([(1000, 1000, 0), (1100, 1000, 1000)], 0.05),
        ([(1000, 1000, 0), (0, 0, 1100)], 0.1),  # all of it sold and taken out
        ([(1000, 1000, 0), (0, 0, 1000), (0, 0, 0)], 0),  # nothing to earn on
        ([(-500, 0, 0), (200, 100, 0)], 0),  # below nothing
        ([(1e-10, 0, 0), (0, 0, 0)], 0),  # a rounding remainder is nothing
    ],
)
def test_a_daily_return_has_money_in_at_the_start_and_out_at_the_end(
    days: list[tuple[float, float, float]], last: float
) -> None:
    """Decided 2026-12-13."""
    assert returns(_rows(*days))[-1].earned == pytest.approx(last)


def test_days_that_start_or_end_below_zero_earn_nothing_and_the_index_goes_on() -> None:
    """Decided 2026-12-13: assets below 0 mean a missing row, not a loss."""
    days = [(1000, 1000, 0), (1100, 0, 0)]
    days += [(-500, 0, 0)]  # into it: -145% otherwise
    days += [(-400, 0, 0), (-300, 1000, 0)]  # in it, money put in or not
    days += [(700, 600, 0)]  # out of it: 700 / 300, +133% otherwise
    out = returns(_rows(*days, (770, 0, 0)))
    assert [r.earned for r in out] == pytest.approx([0, 0.1, 0, 0, 0, 0, 0.1])
    assert [r.index for r in out] == pytest.approx([1, 1.1, 1.1, 1.1, 1.1, 1.1, 1.21])
    # A rounding remainder below 0 is 0: all of it sold and taken out still earns.
    assert returns(_rows((1000, 1000, 0), (-1e-10, 0, 1100)))[-1].earned == pytest.approx(0.1)


def test_the_index_chains_the_days_and_the_drawdown_is_from_its_peak() -> None:
    days = _rows((90, 100, 0), (99, 0, 0), (0, 0, 108.9), (0, 0, 0), (198, 200, 0))
    out = returns(days)
    assert [r.index for r in out] == pytest.approx([0.9, 0.99, 1.089, 1.089, 1.07811])
    # The first day already counts from the 1 before it.
    assert [r.drawdown for r in out] == pytest.approx([-0.1, -0.01, 0, 0, -0.01])


def test_a_history_cut_at_its_start_begins_at_one() -> None:
    """What was there the day before its first row is not computed, so that row earns 0."""
    out = returns(_rows((500, 100, 0), (550, 0, 0)), cut=True)
    assert [r.index for r in out] == pytest.approx([1, 1.1])


def test_only_deposits_and_withdrawals_are_money_in_and_out() -> None:
    trades = [
        _won(1, Kind.DEPOSIT, 1_000_000),
        _won(2, Kind.WITHDRAWAL, 300_000),
        _won(2, Kind.DEPOSIT, 100_000),
        _won(3, Kind.DIVIDEND, 7000, STOCK),
        _won(3, Kind.INTEREST, 1000),
        _won(3, Kind.FEE, 800),
        replace(_won(3, Kind.TRANSFER, 50_000), to_account="B"),
    ]
    out = daily_assets(trades, [_day(1), _day(2), _day(3)], {})
    assert [(r.put_in, r.taken_out) for r in out.rows] == [
        (1_000_000, 0),
        (100_000, 300_000),
        (0, 0),
    ]
    assert returns(out.rows)[-1].earned == pytest.approx(7200 / 800_000)


USD_IN = Trade(_day(2), "A", Kind.DEPOSIT, None, "USD", None, 2000)
SHARES = Trade(_day(2), "A", Kind.BUY, "AAPL", "USD", 10, 1000)


@pytest.mark.parametrize(
    "trades",
    [
        [USD_IN, replace(USD_IN, day=_day(4), kind=Kind.WITHDRAWAL, amount=1000)],
        [USD_IN, replace(USD_IN, day=_day(4), kind=Kind.WITHDRAWAL)],
        # Without tracked cash, and with no currency on the later row: the code's holds.
        [SHARES, replace(SHARES, day=_day(4), currency=None)],
        [
            replace(SHARES, day=_day(1)),
            replace(SHARES, kind=Kind.SELL),
            replace(SHARES, day=_day(4)),
        ],
    ],
)
def test_foreign_money_in_and_out_is_worth_its_days_rate(trades: list[Trade]) -> None:
    """As the totals are. At its average cost, as net deposits have it, taking dollars out
    after a rise of the dollar would read as a loss."""
    rates = {"USD": {_day(1): 1300.0, _day(3): 1400.0}}
    closes = {"AAPL": {_day(1): 100.0}}
    out = daily_assets(trades, [_day(n) for n in (1, 2, 3, 4)], closes, rates)
    assert returns(out.rows)[-1].earned == pytest.approx(0)


def test_without_tracked_cash_a_dividend_is_earned_though_no_cash_is_counted() -> None:
    """Its money leaves what is counted, as a sale's does, so it stands as taken out."""
    trades = [BUY, _won(5, Kind.DIVIDEND, 5100, STOCK)]
    out = daily_assets(trades, [_day(2), _day(3), _day(4), _day(5)], {STOCK: {_day(2): 51_000.0}})
    assert [(r.put_in, r.taken_out) for r in out.rows] == [(500_000, 0), (0, 0), (0, 0), (0, 5100)]
    assert [r.earned for r in returns(out.rows)] == pytest.approx([0.02, 0, 0, 0.01])


def test_an_exchange_between_two_foreign_currencies_does_not_turn_cash_tracking_on() -> None:
    """Only a deposit and a currency bought with the base do, as on the sheet."""
    trades = [Trade(_day(2), "A", Kind.FX_BUY, "EUR", "USD", 920, 1000)]
    rates = {"USD": {_day(2): 1300.0}, "EUR": {_day(2): 1400.0}}
    assert _totals(daily_assets(trades, [_day(2)], {}, rates)) == [0]
    out = daily_assets([IN, *trades], [_day(2)], {}, rates)
    assert _totals(out) == [1_000_000 - 1_300_000 + 1_288_000]


def test_a_rounding_remainder_is_not_cash() -> None:
    """0.1 + 0.2 - 0.3 dollars is no dollar: with no rate to value it, none is needed."""
    usd = [
        Trade(_day(2), "A", kind, "USD", None, quantity, quantity * 1000)
        for kind, quantity in ((Kind.FX_BUY, 0.1), (Kind.FX_BUY, 0.2), (Kind.FX_SELL, 0.3))
    ]
    assert _totals(daily_assets([IN, *usd], [_day(2)], {})) == [pytest.approx(1_000_000)]


def test_a_currency_written_on_a_later_row_holds_for_the_days_before_it() -> None:
    code = "LON:VOD"
    first = Trade(_day(2), "A", Kind.BUY, code, None, 1, 100)
    trades = [first, replace(first, day=_day(9), currency="GBP")]
    rates = {"GBP": {_day(1): 1800.0}}
    out = daily_assets(trades, [_day(5)], {code: {_day(2): 110.0}}, rates)
    assert _totals(out) == [198_000]


def test_a_code_of_unknown_currency_counts_for_nothing() -> None:
    trades = [IN, Trade(_day(2), "A", Kind.BUY, "LON:VOD", None, 1, 100)]
    assert _totals(daily_assets(trades, [_day(5)], {"LON:VOD": {_day(2): 1.0}})) == [1_000_000]


def test_shares_a_corporate_action_brought_take_the_old_codes_currency() -> None:
    trades = [
        Trade(_day(2), "A", Kind.BUY, "NASDAQ:OLD", None, 10, 1000),
        Trade(_day(5), "A", Kind.MERGER, "LON:NEW", "NASDAQ:OLD", 5, 10),
    ]
    rates = {"USD": {_day(1): 1000.0}}
    out = daily_assets(trades, [_day(4), _day(5)], {"LON:NEW": {_day(5): 300.0}}, rates)
    assert _totals(out) == [1_000_000, 1_500_000]  # at cost, then 5 shares at 300


def test_a_day_with_no_rate_takes_todays_and_without_one_is_refused() -> None:
    trades = [Trade(_day(2), "A", Kind.FX_BUY, "USD", None, 10, 12_000)]
    assert _totals(daily_assets(trades, [_day(2)], {}, today={"USD": 1300.0})) == [1000]
    with pytest.raises(ValueError, match="no rate"):
        daily_assets(trades, [_day(2)], {})


@pytest.mark.parametrize("example", [sample.WALKTHROUGH, sample.EDGE_CASES], ids=["walk", "edge"])
def test_at_cost_the_total_is_the_money_in_and_the_gains(example: sample.Example) -> None:
    """With no quote and one rate for every day, the last day's total is the cost of what is
    held plus the cash: what the trades alone decide."""
    flat = {"USD": 1450.0, "JPY": 9.5, "EUR": 1600.0, "HKD": 180.0, "CNY": 200.0}
    last = max(t.day for t in example.trades)
    rates = {cur: {date(2025, 1, 1): rate} for cur, rate in flat.items()}
    out = daily_assets(example.trades, [last], {}, rates)
    whole = calculate(example.trades, dated=rates)
    cash = sum(v * flat.get(cur, 1) for cur, v in whole.cash.items())
    cost = sum(p.cost_krw for p in whole.positions.values())
    assert out.rows[0].total == pytest.approx(cash + cost)
    assert out.rows[0].net_in == pytest.approx(whole.totals.net_in)
