"""Total assets on past days in plain Python, independent of the sheet's formulas (#50).

The history is computed from the trades, never recorded: a day's total is what the trades
up to it leave (`reference.calculate`), at that day's closes and rates. Today's row is not
computed here: it is the current total the sheet's cards show (decided 2026-12-13). The rules
are in docs/builder/calculation-rules.md, "Total assets on past days".
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date

from .reference import DatedRates, Result, calculate, code_currencies, rate_on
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
    since: date | None = None  # with no day it counts only today, so on no day here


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
    #: The codes held in the period that got no slot, for the warning to name.
    without_slot: list[str] = field(default_factory=list)


def _without_slot(whole: Result, on: Sequence[Result], known: Mapping[str, str | None],
                  slots: int) -> list[str]:  # fmt: skip
    """The codes held on any of the days, the ones held now first, past the slots."""
    in_period = [c for c in whole.positions if known.get(c)
                 and any(c in r.positions and r.positions[c].quantity for r in on)]  # fmt: skip
    in_period.sort(key=lambda c: whole.positions[c].quantity == 0)  # keeps each part's order
    return in_period[slots:]


def daily_assets(trades: Iterable[Trade], days: Iterable[date],
                 closes: Mapping[str, Mapping[date, float]], dated: DatedRates | None = None, *,
                 manual: Mapping[str, Manual] | None = None, base: str = "KRW",
                 today: Mapping[str, float] | None = None, slots: int = SLOTS,
                 ) -> Daily:  # fmt: skip
    """Total assets, net deposits and the part valued by hand on each of `days`.

    `closes` holds each code's past closes by day, in its currency (a minor unit already
    divided) and adjusted for every split so far, as Google gives them. `dated` and `today`
    are rates into `base` as `calculate` takes them; a day with no dated rate takes today's,
    and without one ValueError is raised."""
    rows, days = list(trades), list(days)
    whole = calculate(rows, base, today, dated)
    known = code_currencies(rows)
    # The sheet's setting, one for the whole of it: the type of any row it counts.
    counted = {rows[i].kind for i in whole.worth}
    tracked = bool(counted & {Kind.DEPOSIT, Kind.FX_BUY})
    on = [calculate(rows, base, today, dated, until=day) for day in days]
    out = Daily(without_slot=_without_slot(whole, on, known, slots))

    def rate(cur: str, day: date) -> float:
        if cur == base:
            return 1
        found = rate_on(dated, cur, day)
        found = (today or {}).get(cur) if found is None else found
        if found is None:
            msg = f"{day}: no rate for {cur}"
            raise ValueError(msg)
        return found

    for day, then in zip(days, on, strict=True):
        total = by_hand = 0.0
        if tracked:
            total = sum(v * rate(cur, day) for cur, v in then.cash.items() if v)
        for code, held in then.positions.items():
            cur = known.get(code)
            if not held.quantity or not cur:
                continue
            shares = held.quantity
            for split_day, split_code, ratio in whole.splits:
                if split_code == code and split_day > day:
                    shares *= ratio
            typed = (manual or {}).get(code)
            # The last close on or before the day, however old (decided 2026-12-13).
            close = None if code in out.without_slot else rate_on(closes, code, day)
            hand = True
            if typed and typed.since and typed.since <= day:
                value = shares * typed.price * rate(cur, day)
            elif close is not None:
                value, hand = shares * close * rate(cur, day), False
            else:
                value = held.cost_krw
            total += value
            by_hand += value if hand else 0
        net_in = then.totals.net_in
        if not tracked:
            net_in = sum(_STANDS_IN.get(rows[i].kind, 0) * v for i, v in then.worth.items())
        out.rows.append(DayAssets(day, total, net_in, by_hand))
    return out
