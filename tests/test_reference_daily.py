"""The reference model of total assets on past days (#50). Amounts are worked by hand."""

from __future__ import annotations

from datetime import date

import pytest

from owlfolio import sample
from owlfolio.reference import calculate
from owlfolio.reference_daily import Daily, Manual, daily_assets
from owlfolio.trades import Kind, Trade

STOCK = "KRX:005930"


def _day(n: int, month: int = 1) -> date:
    return date(2026, month, n)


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


def test_a_holding_before_a_split_is_counted_in_todays_shares() -> None:
    """Decided 2026-12-13: Google's past closes are split-adjusted."""
    trades = [
        _won(2, Kind.BUY, 10_000, STOCK, 10),
        Trade(_day(10), "A", Kind.SPLIT, STOCK, None, 90),
        Trade(_day(20), "A", Kind.SPLIT, STOCK, None, -50),  # then two into one
    ]
    closes = {STOCK: {_day(2): 230.0}}
    out = daily_assets(trades, [_day(9), _day(10), _day(20)], closes)
    assert _totals(out) == [11_500, 11_500, 11_500]  # 10 x 10 / 2 = 50 of today's shares


def test_two_accounts_split_rows_make_one_ratio() -> None:
    trades = [
        _won(2, Kind.BUY, 10_000, STOCK, 10),
        Trade(_day(2), "B", Kind.BUY, STOCK, "KRW", 10, 10_000),
        Trade(_day(10), "A", Kind.SPLIT, STOCK, None, 90),
        Trade(_day(10), "B", Kind.SPLIT, STOCK, None, 90),
    ]
    out = daily_assets(trades, [_day(9), _day(10)], {STOCK: {_day(2): 115.0}})
    assert _totals(out) == [pytest.approx(23_000)] * 2


@pytest.mark.parametrize(("kind", "quantity"), [(Kind.BUY, 100), (Kind.SELL, 5), (Kind.SELL, 50)])
def test_a_numbered_trade_on_the_day_of_a_split_leaves_its_ratio(kind: Kind, quantity: int) -> None:
    """A split is made before the market opens, whatever the day's rows are numbered."""
    trades = [
        _won(2, Kind.BUY, 10_000, STOCK, 10),
        Trade(_day(10), "A", kind, STOCK, "KRW", quantity, 1000, order=1),
        Trade(_day(10), "A", Kind.SPLIT, STOCK, None, 90),
    ]
    assert _totals(daily_assets(trades, [_day(9)], {STOCK: {_day(2): 115.0}})) == [11_500]


def test_more_sold_than_bought_is_counted_in_todays_shares_too() -> None:
    trades = [
        _won(2, Kind.SELL, 10_000, STOCK, 10),
        Trade(_day(10), "A", Kind.SPLIT, STOCK, None, -90),
    ]
    out = daily_assets(trades, [_day(9), _day(10)], {STOCK: {_day(2): 115.0}})
    assert _totals(out) == [-11_500, -11_500]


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


def test_a_manual_price_with_no_date_counts_on_no_past_day() -> None:
    out = daily_assets([IN, BUY], [_day(5)], CLOSES, manual={STOCK: Manual(60_000)})
    assert _totals(out) == [1_020_000]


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
    trades = [
        _won(2, Kind.BUY, 100, parts, 0.1),
        _won(2, Kind.BUY, 200, parts, 0.2),
        _won(3, Kind.BUY, 100, held, 1),
        _won(9, Kind.SELL, 300, parts, 0.3),
    ]
    closes = {code: {_day(2): 500.0} for code in (parts, held)}
    assert daily_assets(trades, [_day(5)], closes, slots=1).without_slot == [parts]


def test_without_tracked_cash_only_the_holdings_count() -> None:
    """No deposit and no bought currency: buys and sales stand in for money in and out."""
    trades = [BUY, _won(5, Kind.SELL, 104_000, STOCK, 2), _won(6, Kind.DIVIDEND, 1000, STOCK)]
    out = daily_assets(trades, [_day(2), _day(5), _day(6)], CLOSES)
    assert _totals(out) == [510_000, 416_000, 416_000]
    assert [row.net_in for row in out.rows] == [500_000, 396_000, 395_000]
    # A deposit on a later day tracks cash on every day, as the sheet does.
    later = daily_assets([*trades, _won(9, Kind.DEPOSIT, 1)], [_day(2)], CLOSES)
    assert _totals(later) == [10_000]


def test_a_currency_written_on_a_later_row_holds_for_the_days_before_it() -> None:
    code = "LON:VOD"
    trades = [
        Trade(_day(2), "A", Kind.BUY, code, None, 1, 100),
        Trade(_day(9), "A", Kind.BUY, code, "GBP", 1, 100),
    ]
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
