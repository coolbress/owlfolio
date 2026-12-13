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
    Result,
    between,
    calculate,
    code_currencies,
    normal_code,
    rate_on,
)
from .trades import Kind, Trade

#: How many codes get their past closes; one past these counts at its cost.
SLOTS = 100

#: Without tracked cash, what stands in for money put in and for money taken out.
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

    @property
    def hand_share(self) -> float:
        return self.by_hand / self.total if self.total else 0.0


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
    tracked = bool(counted & {Kind.DEPOSIT, Kind.FX_BUY})
    on = [calculate(rows, base, today, dated, until=day) for day in days]
    past_slots, at_cost = _past_the_slots(whole, on, known, slots), set()
    out = Daily()

    # A split is made before its day's trades, so its ratio is of what the day before left:
    # the shares with the day's split rows over the shares without them.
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

    def rate(cur: str, day: date) -> float:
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

    for day, then in zip(days, on, strict=True):
        total = by_hand = 0.0
        if tracked:
            cash = then.cash.items()
            total = sum(v * rate(cur, day) for cur, v in cash if abs(v) >= DUST)
        for code, held in then.positions.items():
            cur, shares = known.get(code), _shares(then, code)
            if not shares or not cur:
                continue
            for split_day, split_code, ratio in splits:
                if split_code == code and split_day > day:
                    shares *= ratio
            typed = (manual or {}).get(code)
            # The last close on or before the day, however old (decided 2026-12-13).
            close = None if code in past_slots else rate_on(closes, code, day)
            # The sheet asks Google for no quote of a code with a typed price.
            if now and day == now.day and close is not None and not typed:
                close = now.quotes.get(code, close)
            hand = True
            if typed and typed.since and typed.since <= day:
                value = shares * typed.price * rate(cur, day)
            elif close is not None:
                value, hand = shares * close * rate(cur, day), False
            else:
                value = held.cost_krw
                at_cost.add(code)
            total += value
            by_hand += value if hand else 0
        net_in = then.totals.net_in
        if not tracked:
            net_in = sum(_STANDS_IN.get(rows[i].kind, 0) * v for i, v in then.worth.items())
        out.rows.append(DayAssets(day, total, net_in, by_hand))
    out.without_slot = [code for code in past_slots if code in at_cost]
    return out
