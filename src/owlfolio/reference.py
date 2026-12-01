"""The calculation rules in plain Python, independent of the sheet's formulas.

The check sheet sets these numbers beside the formulas' results for the same
trades; two separate implementations that agree are the evidence the formulas
are right. Only what the trades alone decide is computed here: nothing that
depends on today's prices or exchange rates. The rules it follows are in
docs/builder/calculation-rules.md.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

from .trades import FX_KINDS, Kind, Trade

#: Codes on these exchanges trade in won; every other code in dollars.
WON_EXCHANGES = ("KRX:", "KOSDAQ:")

_INFLOW = frozenset({Kind.DEPOSIT, Kind.SELL, Kind.DIVIDEND, Kind.INTEREST})


@dataclass
class Position:
    """One code's quantity and cost after the last trade."""

    quantity: float = 0
    cost: float = 0.0  # in the code's currency
    cost_krw: float = 0.0


@dataclass
class Pool:
    """One currency's cash balance and the won it cost."""

    units: float = 0.0
    basis_krw: float = 0.0


@dataclass
class Totals:
    """Sums over every trade, in won."""

    net_in: float = 0.0  # deposits less withdrawals
    realized: float = 0.0  # realised gain on sales
    income: float = 0.0  # dividends and interest, after tax
    tax: float = 0.0  # tax withheld from dividends and interest
    fx_gain: float = 0.0  # realised FX gain


@dataclass
class Result:
    """What the trades alone decide. `positions` keeps first-appearance order."""

    positions: dict[str, Position] = field(default_factory=dict)
    cash: dict[str, float] = field(default_factory=dict)
    pools: dict[str, Pool] = field(default_factory=dict)
    totals: Totals = field(default_factory=Totals)


def currency_of(trade: Trade) -> str:
    """The trade's currency: the code's, else the one written, else a default."""
    if trade.code:
        return "KRW" if trade.code.startswith(WON_EXCHANGES) else "USD"
    if trade.currency:
        return trade.currency
    return "USD" if trade.kind in FX_KINDS else "KRW"


def _spend(pool: Pool, amount: float, krw_out: float, totals: Totals) -> None:
    """Take `amount` out of the pool, worth `krw_out` won, and book the FX gain."""
    gone = pool.basis_krw * min(1, amount / pool.units) if pool.units > 0 else 0
    totals.fx_gain += (krw_out - gone) if pool.units > 0 else 0
    pool.units -= amount
    pool.basis_krw -= gone


def _exchange(trade: Trade, cur: str, pool: Pool, out: Result) -> None:
    qty, price, fee = trade.quantity or 0, trade.price or 0, trade.fee or 0
    buy = trade.kind is Kind.FX_BUY
    sign = 1 if buy else -1
    krw = qty * price + fee if buy else qty * price - fee
    out.cash[cur] = out.cash.get(cur, 0) + sign * qty
    out.cash["KRW"] = out.cash.get("KRW", 0) - sign * krw
    if buy:
        pool.units += qty
        pool.basis_krw += krw
    else:
        _spend(pool, qty, krw, out.totals)


def _won_rate(trade: Trade, cur: str, pool: Pool) -> float:
    if cur == "KRW":
        return 1
    if trade.rate:
        return trade.rate
    if pool.units > 0:
        return pool.basis_krw / pool.units  # the average rate of the currency held
    msg = f"{trade.day} {trade.kind}: the won value depends on today's rate"
    raise ValueError(msg)


def _settle(trade: Trade, cur: str, pool: Pool, out: Result) -> None:
    kind, qty, price, fee = trade.kind, trade.quantity or 0, trade.price or 0, trade.fee or 0
    gross = 0 if kind is Kind.SPLIT else (qty * price if kind in (Kind.BUY, Kind.SELL) else price)
    if kind is Kind.BUY:
        net = gross + fee
    elif kind in (Kind.SELL, Kind.DIVIDEND, Kind.INTEREST):
        net = gross - fee
    else:
        net = gross
    rate = _won_rate(trade, cur, pool)
    krw = net * rate
    totals = out.totals
    if kind in (Kind.DEPOSIT, Kind.WITHDRAWAL):
        totals.net_in += krw if kind is Kind.DEPOSIT else -krw
    if kind in (Kind.DIVIDEND, Kind.INTEREST):
        totals.income += krw
        totals.tax += fee * rate
    if kind in (Kind.BUY, Kind.SPLIT):
        held = out.positions.setdefault(trade.code or "", Position())
        held.quantity += qty
        if kind is Kind.BUY:
            held.cost += net
            held.cost_krw += krw
    if kind is Kind.SELL:
        held = out.positions[trade.code or ""]
        part = min(1, qty / held.quantity) if held.quantity > 0 else 0
        totals.realized += krw - held.cost_krw * part
        held.quantity -= qty
        held.cost *= 1 - part
        held.cost_krw *= 1 - part
    if kind is Kind.SPLIT:
        return
    inflow = kind in _INFLOW
    out.cash[cur] = out.cash.get(cur, 0) + (net if inflow else -net)
    if cur != "KRW":
        if inflow:
            pool.units += net
            pool.basis_krw += krw
        else:
            _spend(pool, net, krw, totals)


def calculate(trades: Iterable[Trade]) -> Result:
    """Run the trades in (date, row) order and return what they decide.

    Trades of the same date keep the order they are given in, as rows of one
    day keep their row order on the sheet. Raises ValueError for a foreign
    trade with no rate written and no currency held: its won value depends on
    today's rate.
    """
    out = Result()
    for trade in sorted(trades, key=lambda t: t.day):  # sorted() is stable
        cur = currency_of(trade)
        pool = out.pools.setdefault(cur, Pool())
        if trade.kind in FX_KINDS:
            _exchange(trade, cur, pool, out)
        else:
            _settle(trade, cur, pool, out)
    return out
