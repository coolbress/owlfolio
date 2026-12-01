"""The calculation rules in plain Python, independent of the sheet's formulas.

The check sheet sets these numbers beside the formulas' results for the same
trades; two separate implementations that agree are the evidence the formulas
are right. Only what the trades alone decide is computed here: nothing that
depends on today's prices or exchange rates. The rules it follows are in
docs/builder/calculation-rules.md.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field, replace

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


def normal_code(code: str | None) -> str | None:
    """The code as the sheet keys it: trimmed, upper case, six digits on KRX."""
    if code is None:
        return None
    code = re.sub(" +", " ", code).strip(" ")  # Google Sheets' TRIM
    return f"KRX:{code}" if re.fullmatch("[0-9]{6}", code) else code.upper()


def currency_of(trade: Trade) -> str:
    """The trade's currency: the one written, else the code's exchange's, else a default."""
    if trade.currency:
        return trade.currency
    if trade.code:
        return "KRW" if trade.code.startswith(WON_EXCHANGES) else "USD"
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


def _net(trade: Trade) -> float:
    """The money the trade moves in its currency: a buy's fee added, others' taken off."""
    kind, qty, price, fee = trade.kind, trade.quantity or 0, trade.price or 0, trade.fee or 0
    if kind is Kind.BUY:
        return qty * price + fee
    if kind is Kind.SELL:
        return qty * price - fee
    if kind in (Kind.DIVIDEND, Kind.INTEREST):
        return price - fee
    return price


def _hold(trade: Trade, net: float, krw: float, out: Result) -> None:
    """Change the code's position for a buy or a sale, and book a sale's realised gain."""
    held = out.positions.setdefault(trade.code or "", Position())
    qty = trade.quantity or 0
    if trade.kind is Kind.BUY:
        held.quantity += qty
        held.cost += net
        held.cost_krw += krw
        return
    part = min(1, qty / held.quantity) if held.quantity > 0 else 1  # none held: all goes
    out.totals.realized += krw - held.cost_krw * part
    held.quantity -= qty
    held.cost *= 1 - part
    held.cost_krw *= 1 - part


def _move_cash(trade: Trade, cur: str, pool: Pool, out: Result, net: float, krw: float) -> None:
    inflow = trade.kind in _INFLOW
    out.cash[cur] = out.cash.get(cur, 0) + (net if inflow else -net)
    if cur == "KRW":
        return
    if inflow:
        pool.units += net
        pool.basis_krw += krw
    else:
        _spend(pool, net, krw, out.totals)


def _settle(trade: Trade, cur: str, pool: Pool, out: Result) -> None:
    kind = trade.kind
    if kind is Kind.SPLIT:  # moves no money, so needs no rate
        out.positions.setdefault(trade.code or "", Position()).quantity += trade.quantity or 0
        return
    net = _net(trade)
    rate = _won_rate(trade, cur, pool)
    krw = net * rate
    totals = out.totals
    if kind in (Kind.DEPOSIT, Kind.WITHDRAWAL):
        totals.net_in += krw if kind is Kind.DEPOSIT else -krw
    if kind in (Kind.DIVIDEND, Kind.INTEREST):
        totals.income += krw
        totals.tax += (trade.fee or 0) * rate
    if kind in (Kind.BUY, Kind.SELL):
        _hold(trade, net, krw, out)
    _move_cash(trade, cur, pool, out, net, krw)


def _as_the_sheet_reads(trades: Iterable[Trade]) -> list[Trade]:
    """Codes keyed as the sheet keys them, each carrying its code's written currency.

    A currency written on a code's rows holds for every row of that code; written
    on several, the bottom row on the sheet wins (the ticker table's rule), whatever
    the dates.
    """
    rows = [replace(t, code=normal_code(t.code)) for t in trades]
    written = {t.code: t.currency for t in rows if t.code and t.currency}
    return [replace(t, currency=written.get(t.code, t.currency)) if t.code else t for t in rows]


def calculate(trades: Iterable[Trade]) -> Result:
    """Run the trades in (date, row) order and return what they decide.

    Trades of the same date keep the order they are given in, as rows of one
    day keep their row order on the sheet. Raises ValueError for a foreign
    trade with no rate written and no currency held: its won value depends on
    today's rate.
    """
    out = Result()
    for trade in sorted(_as_the_sheet_reads(trades), key=lambda t: t.day):  # sorted() is stable
        cur = currency_of(trade)
        pool = out.pools.setdefault(cur, Pool())
        if trade.kind in FX_KINDS:
            _exchange(trade, cur, pool, out)
        else:
            _settle(trade, cur, pool, out)
    return out
