"""Total assets on past days in plain Python, independent of the sheet's formulas (#50).

The history is computed from the trades, never recorded: a day's total is what the trades
up to it leave (`reference.calculate`), at that day's closes and rates. Today is valued in the
same way, at the quotes and rates of now (`Now`), so it may differ from the total on the cards
(decided 2026-12-13). The rules are in docs/builder/calculation-rules.md, "Total assets on
past days".
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta

from .reference import (
    DUST,
    DatedRates,
    Position,
    Result,
    between,
    calculate,
    code_currencies,
    net_money,
    normal_code,
    rate_on,
)
from .trades import Kind, Trade

#: How many codes get their past closes; one past these counts at its cost.
SLOTS = 100

#: Money put in (1) and taken out (-1). Without tracked cash the second stands in for the
#: first: a dividend leaves what is counted, as a sale's money does, and so is earned.
_IN_OUT = {Kind.DEPOSIT: 1, Kind.WITHDRAWAL: -1}
_STANDS_IN = {Kind.BUY: 1, Kind.FEE: 1, Kind.SELL: -1, Kind.DIVIDEND: -1, Kind.INTEREST: -1,
              Kind.RETURN_OF_CAPITAL: -1}  # fmt: skip


@dataclass(frozen=True)
class Manual:
    """A price typed for a code, in its currency, and the day it was typed."""

    price: float
    since: date | None = None  # with no day it counts on no day of the history


@dataclass(frozen=True)
class Now:
    """Today, and what Google gives at this moment: quotes by code, rates by currency."""

    day: date
    quotes: Mapping[str, float] = field(default_factory=dict)
    rates: Mapping[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class DayAssets:
    """One day's row, in the base currency."""

    day: date
    total: float
    net_in: float
    by_hand: float  # the part of the total at a typed price or at cost
    put_in: float = 0.0  # on the day itself, at its rate, apart from what was taken out
    taken_out: float = 0.0

    @property
    def hand_share(self) -> float:
        return self.by_hand / self.total if self.total else 0.0


@dataclass(frozen=True)
class DayReturn:
    """What a day earned, and the days chained into an index that starts from 1."""

    day: date
    earned: float
    index: float
    peak: float

    @property
    def drawdown(self) -> float:
        return self.index / self.peak - 1


def returns(rows: Sequence[DayAssets], *, cut: bool = False) -> list[DayReturn]:
    """The return of each of `rows`, one for every day on the calendar (decided 2026-12-13).

    Money put in is there from the start of its day and money taken out until its end. A day
    with nothing to earn on earns 0 and the index goes on, and so does a day that starts or ends
    below 0, where a row is missing. With `cut`, trades came before the first row: what was
    there at its start is not known, so it earns 0."""
    out: list[DayReturn] = []
    before, index, peak = 0.0, 1.0, 1.0
    for n, row in enumerate(rows):
        base = before + row.put_in
        unknown = (cut and n == 0) or min(before, row.total) < -DUST
        earned = 0.0 if unknown or base < DUST else (row.total + row.taken_out) / base - 1
        index *= 1 + earned
        peak = max(peak, index)
        out.append(DayReturn(row.day, earned, index, peak))
        before = row.total
    return out


@dataclass
class Daily:
    rows: list[DayAssets] = field(default_factory=list)
    #: The codes that got no slot and counted at cost on a day, for the warning to name.
    without_slot: list[str] = field(default_factory=list)


def _shares(result: Result, code: str) -> float:
    """What is held of `code`; a remainder such as 0.1 + 0.2 - 0.3 leaves is nothing."""
    held = result.positions.get(code)
    return held.quantity if held and abs(held.quantity) > 1e-9 else 0.0


def _past_the_slots(whole: Result, on: Sequence[Result], known: Mapping[str, str | None],
                    slots: int) -> list[str]:  # fmt: skip
    """The codes held on any of the days, the ones held now first, past the slots."""
    in_period = [c for c in whole.positions if known.get(c) and any(_shares(r, c) for r in on)]
    in_period.sort(key=lambda c: _shares(whole, c) == 0)  # keeps each part's order
    return in_period[slots:]


def _rate(cur: str, day: date, *, base: str, dated: DatedRates | None,
          today: Mapping[str, float] | None, now: Now | None) -> float:  # fmt: skip
    """`cur` into `base` on `day`: 1 for the base, the rate of `now` on its day, else the
    dated rate, else today's."""
    if cur == base:
        return 1
    if now and day == now.day and cur in now.rates:
        return now.rates[cur]
    found = rate_on(dated, cur, day)
    found = (today or {}).get(cur) if found is None else found
    if found is None:
        msg = f"{day}: no rate for {cur}"
        raise ValueError(msg)
    return found


def _splits(rows: list[Trade], whole: Result, base: str, today: Mapping[str, float] | None,
            dated: DatedRates | None) -> list[tuple[date, str, float]]:  # fmt: skip
    """Each split's day, code and ratio. A split is made before its day's trades, so its
    ratio is of what the day before left: the shares with the day's split rows over the
    shares without them."""
    added: dict[tuple[date, str], float] = {}
    for i in whole.worth:
        if rows[i].kind is Kind.SPLIT:
            key = rows[i].day, normal_code(rows[i].code) or ""
            added[key] = added.get(key, 0) + (rows[i].quantity or 0)
    splits: list[tuple[date, str, float]] = []
    for (day, code), more in added.items():
        before = _shares(calculate(rows, base, today, dated, until=day - timedelta(1)), code)
        if before and (before + more) / before > 0:
            splits.append((day, code, (before + more) / before))
    return splits


@dataclass
class _Days:
    """What `daily_assets` reads on every day, so that each day's sums are methods of their own."""

    rows: list[Trade]
    known: Mapping[str, str | None]
    base: str
    dated: DatedRates | None
    today: Mapping[str, float] | None
    now: Now | None
    manual: Mapping[str, Manual] | None
    tracked: bool
    past_slots: list[str]
    splits: list[tuple[date, str, float]]
    at_cost: set[str] = field(default_factory=set)

    def rate(self, cur: str, day: date) -> float:
        return _rate(cur, day, base=self.base, dated=self.dated, today=self.today, now=self.now)

    def money_of(self, trade: Trade) -> str:
        """The currency of a row the totals count: its code's, else the one written."""
        return self.known.get(normal_code(trade.code) or "") or trade.currency or self.base

    def value(self, code: str, held: Position, then: Result, day: date,
              closes: Mapping[str, Mapping[date, float]]) -> tuple[float, bool] | None:  # fmt: skip
        """What `code` is worth on `day`, and whether by hand; None when it counts for nothing."""
        cur, shares = self.known.get(code), _shares(then, code)
        if not shares or not cur:
            return None
        for split_day, split_code, ratio in self.splits:
            if split_code == code and split_day > day:
                shares *= ratio
        typed = (self.manual or {}).get(code)
        # The last close on or before the day, however old (decided 2026-12-13).
        close = None if code in self.past_slots else rate_on(closes, code, day)
        # The sheet asks Google for no quote of a code with a typed price.
        if self.now and day == self.now.day and close is not None and not typed:
            close = self.now.quotes.get(code, close)
        if typed and typed.since and typed.since <= day:
            return shares * typed.price * self.rate(cur, day), True
        if close is not None:
            return shares * close * self.rate(cur, day), False
        self.at_cost.add(code)
        return held.cost_krw, True

    def assets(self, then: Result, day: date,
               closes: Mapping[str, Mapping[date, float]]) -> tuple[float, float]:  # fmt: skip
        """The total, and the part of it valued by hand, on `day`."""
        total = by_hand = 0.0
        if self.tracked:
            cash = then.cash.items()
            total = sum(v * self.rate(cur, day) for cur, v in cash if abs(v) >= DUST)
        for code, held in then.positions.items():
            if (got := self.value(code, held, then, day, closes)) is not None:
                value, hand = got
                total += value
                by_hand += value if hand else 0
        return total, by_hand

    def flows(self, then: Result, day: date) -> tuple[float, float, float]:
        """Net deposits up to `day`, and the money put in and taken out on it."""
        rows = self.rows
        signs = _IN_OUT if self.tracked else _STANDS_IN
        net_in = sum(signs.get(rows[i].kind, 0) * v for i, v in then.worth.items())
        # At the day's rate, as the total is: not at the average cost net deposits have.
        of_day = [rows[i] for i in then.worth if rows[i].day == day and rows[i].kind in signs]
        flows = [signs[t.kind] * net_money(t) * self.rate(self.money_of(t), day) for t in of_day]
        put_in, taken_out = (sum(max(sign * v, 0) for v in flows) for sign in (1, -1))
        return net_in, put_in, taken_out


def daily_assets(trades: Iterable[Trade], days: Iterable[date],
                 closes: Mapping[str, Mapping[date, float]], dated: DatedRates | None = None, *,
                 manual: Mapping[str, Manual] | None = None, base: str = "KRW",
                 today: Mapping[str, float] | None = None, now: Now | None = None,
                 slots: int = SLOTS) -> Daily:  # fmt: skip
    """Total assets, net deposits and the part valued by hand on each of `days`.

    `closes` holds each code's past closes by day, in its currency (a minor unit already
    divided) and adjusted for every split so far, as Google gives them. `dated` and `today`
    are rates into `base` as `calculate` takes them; a day with no dated rate takes today's,
    and without one ValueError is raised. On the day of `now`, its rates and quotes come first,
    a quote only for a code with a close and no typed price."""
    rows, days = list(trades), list(days)
    whole = calculate(rows, base, today, dated)
    known = code_currencies(rows)
    # The sheet's setting, one for the whole of it: the type of any row it counts. A currency
    # bought with another foreign one (#49) is a type of its own there and turns nothing on.
    counted = {rows[i].kind for i in whole.worth if between(rows[i], base) is None}
    on = [calculate(rows, base, today, dated, until=day) for day in days]
    ctx = _Days(rows, known, base, dated, today, now, manual,
                bool(counted & {Kind.DEPOSIT, Kind.FX_BUY}),
                _past_the_slots(whole, on, known, slots),
                _splits(rows, whole, base, today, dated))  # fmt: skip
    out = Daily()
    for day, then in zip(days, on, strict=True):
        total, by_hand = ctx.assets(then, day, closes)
        net_in, put_in, taken_out = ctx.flows(then, day)
        out.rows.append(DayAssets(day, total, net_in, by_hand, put_in, taken_out))
    out.without_slot = [code for code in ctx.past_slots if code in ctx.at_cost]
    return out
