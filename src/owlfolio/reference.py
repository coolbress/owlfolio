"""The calculation rules in plain Python, independent of the sheet's formulas.

The check sheet sets these numbers beside the formulas' results for the same
trades; two separate implementations that agree are the evidence the formulas
are right. Only what the trades alone decide is computed here: nothing that
depends on today's prices or on exchange rates, but for what takes its own
day's rate when past rates are given (#50), and a buy's shortfall when today's
are (#47). The rules it follows are in docs/builder/calculation-rules.md.

Every amount is in the base currency the model is given (#38), the won unless
another is named; the fields ending in `_krw` keep the name of the won, the
first base, and hold amounts in whichever base is used.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from datetime import date

from .money import guess
from .trades import CORPORATE_KINDS, FX_KINDS, Kind, Trade

_INFLOW = frozenset({Kind.DEPOSIT, Kind.SELL, Kind.DIVIDEND, Kind.INTEREST,
                     Kind.RETURN_OF_CAPITAL})  # fmt: skip

#: A foreign balance closer to zero than this is zero, here and on the sheet: amounts with
#: cents spent to the last cent leave zero, not a remainder of 1e-15 read as money beyond
#: the pool. A tenth of a cent: no currency here has a smaller unit. Not ROUND: Google
#: Sheets' ROUND(1300000, 8) gives 1300000.00000001 (#109).
DUST = 0.001

#: Past rates into the base: a currency's rate by day, with no entry for some days (#50).
DatedRates = Mapping[str, Mapping[date, float]]


def rate_on(dated: DatedRates | None, cur: str, day: date) -> float | None:
    """The rate of `cur` on `day`: the last one on or before it, as a market closed that
    day has none of its own. None before the first rate, or for a currency with none."""
    rates = (dated or {}).get(cur, {})
    last = max((d for d in rates if d <= day), default=None)
    return None if last is None else rates[last]


def _settled(units: float) -> float:
    return 0 if abs(units) < DUST else units


@dataclass
class Position:
    """One code's quantity and cost after the last trade."""

    quantity: float = 0
    cost: float = 0.0  # in the code's currency
    cost_krw: float = 0.0  # in the base currency


@dataclass
class Pool:
    """One foreign currency's cash balance and what it cost in the base currency."""

    units: float = 0.0
    basis_krw: float = 0.0


@dataclass
class Totals:
    """Sums over every trade, in the base currency."""

    net_in: float = 0.0  # deposits less withdrawals
    realized: float = 0.0  # realised gain on sales
    income: float = 0.0  # dividends and interest, after tax
    tax: float = 0.0  # tax withheld from dividends and interest
    fx_gain: float = 0.0  # realised FX gain
    fees: float = 0.0  # Fee rows: a cost, not money out (#75)


@dataclass
class Account:
    """What one account holds: its cash by currency and its quantity by code. Its cost is
    not kept: a position is one per code, so an account's cost is its quantity at the
    code's average cost (`Result.account_cost`, decided 2026-12-07)."""

    cash: dict[str, float] = field(default_factory=dict)
    quantity: dict[str, float] = field(default_factory=dict)


@dataclass
class Result:
    """What the trades alone decide. `positions` keeps first-appearance order."""

    positions: dict[str, Position] = field(default_factory=dict)
    cash: dict[str, float] = field(default_factory=dict)
    pools: dict[str, Pool] = field(default_factory=dict)
    totals: Totals = field(default_factory=Totals)
    accounts: dict[str, Account] = field(default_factory=dict)
    #: The base cost that went with the shares transfers moved, each at its row's average.
    moved_cost: float = 0.0
    base: str = "KRW"
    #: Each row's value in the base, by its place among the trades given, as the input
    #: sheet's settled-amount column shows it: an exchange's is its amount, the money paid
    #: or received. A split's is 0; a row left out (unknown currency, wrong quantity) has none.
    worth: dict[int, float] = field(default_factory=dict)

    def account_cost(self, account: str, code: str) -> float:
        """The base-currency cost of the shares of `code` an account holds: their quantity
        at the code's average cost, so the accounts' costs add up to the position's."""
        held = self.positions.get(code)
        have = self.accounts.get(account, Account()).quantity.get(code, 0)
        return have * held.cost_krw / held.quantity if held and held.quantity else 0.0

    def account_cash_cost(self, account: str, currency: str) -> float:
        """The base-currency cost of the foreign money an account holds: its balance at the
        currency's average cost; the base itself costs its amount."""
        have = self.accounts.get(account, Account()).cash.get(currency, 0)
        if currency == self.base:
            return have
        pool = self.pools.get(currency)
        return have * pool.basis_krw / pool.units if pool and pool.units else 0.0


def normal_code(code: str | None) -> str | None:
    """The code as the sheet keys it: trimmed and upper case, nothing more."""
    if code is None:
        return None
    return re.sub(" +", " ", code).strip(" ").upper()  # Google Sheets' TRIM


def currency_of(trade: Trade, base: str = "KRW") -> str | None:
    """The trade's currency: the one written, else a near-certain guess from its code
    (`money.GUESSES`), else the base for a row with no code. None is unknown: the sheet
    leaves the row out of every total (#38). Google's own currency for a code is not
    known here; a trade relying on it names its currency instead.

    An exchange's currency is the one bought or sold, its code (#47): three letters
    and not the base. Its money is the base (blank is the base) or another foreign
    currency (#49, `between`); money in the same currency as the code is no exchange and
    is left out, as is one whose foreign amount is not a number above zero (the money alone
    would move, #428). The money's currency is compared as the sheet compares it: trimmed, whatever
    its case."""
    if trade.kind in FX_KINDS:
        code, money = normal_code(trade.code), _money(trade)
        three = code is not None and re.fullmatch("[A-Z]{3}", code) is not None
        bought = _above_zero(trade.quantity)
        paid = money in ("", base) or between(trade, base) is not None
        return code if three and code != base and paid and bought else None
    if trade.currency:
        return trade.currency
    if trade.code:
        return guess(trade.code)
    return base


def _above_zero(qty: object) -> bool:
    """A number above 0: a cell may hold text, whatever the trade's type says."""
    # Python counts a boolean as an int; the sheet's ISNUMBER does not.
    return isinstance(qty, int | float) and not isinstance(qty, bool) and qty > 0


def wrong_quantity(trade: Trade) -> bool:
    """A buy or a sale whose quantity is not a number above 0 (blank, text and TRUE/FALSE
    included), left out of the calculation whole: its shares and its money (#224)."""
    return trade.kind in (Kind.BUY, Kind.SELL) and not _above_zero(trade.quantity)


def _money(trade: Trade) -> str:
    """An exchange's money currency as the sheet compares it: trimmed, upper case."""
    return (trade.currency or "").strip().upper()


def between(trade: Trade, base: str = "KRW") -> tuple[str, str] | None:
    """For an exchange between two foreign currencies (#49), the currency received and
    the currency given; None for any other row.

    Its code and its money are both three letters, both foreign and not the same. A Buy
    currency receives its code and gives its money; a Sell currency gives its code and
    receives its money, so the same conversion may be written from either side. One
    that receives nothing (a Sell currency's amount less its fee not above zero) is no
    conversion, as an exchange with the base whose foreign amount is not above zero."""
    if trade.kind not in FX_KINDS:
        return None
    code, money = normal_code(trade.code) or "", _money(trade)
    if not all(re.fullmatch("[A-Z]{3}", x) for x in (code, money)):
        return None
    if base in (code, money) or code == money:
        return None
    if trade.kind is Kind.FX_SELL and (trade.amount or 0) - (trade.fee or 0) <= 0:
        return None
    return (code, money) if trade.kind is Kind.FX_BUY else (money, code)


def _spend(pool: Pool, amount: float, base_out: float, totals: Totals) -> None:
    """Take `amount` out of the pool, worth `base_out` in the base, and book the FX gain.

    The part held leaves with its share of the cost; the part beyond the pool leaves at a
    cost equal to its value, so the pool's cost goes below zero with its balance (#47).
    Only the part held is weighed against its cost: money spent is worth the pool's
    average (`_base_rate`), so it books no gain, and money sold for the base books the
    base received for the part held less that part's cost."""
    held = min(amount, max(pool.units, 0))
    gone = pool.basis_krw * held / pool.units if held > 0 else 0
    each = base_out / amount if amount else 0
    totals.fx_gain += each * held - gone
    pool.units = _settled(pool.units - amount)
    pool.basis_krw -= gone + each * (amount - held)
    if held > 0 and pool.units == 0:
        # An empty pool holds no cost: what is left of it is an exchange loss (or gain), not
        # a cost carried into the next purchase (#426).
        totals.fx_gain -= pool.basis_krw
        pool.basis_krw = 0


def _exchange(trade: Trade, cur: str, pool: Pool, out: Result, base: str) -> None:
    qty, amount, fee = trade.quantity or 0, trade.amount or 0, trade.fee or 0
    buy = trade.kind is Kind.FX_BUY
    sign = 1 if buy else -1
    paid = amount + fee if buy else amount - fee  # the money paid or received, in the base
    out.cash[cur] = out.cash.get(cur, 0) + sign * qty
    out.cash[base] = out.cash.get(base, 0) - sign * paid
    if buy:
        pool.units = _settled(pool.units + qty)
        pool.basis_krw += paid
    else:
        _spend(pool, qty, paid, out.totals)


def _convert(trade: Trade, got_cur: str, gave_cur: str, out: Result, base: str,
             day_rate: float | None) -> float:  # fmt: skip
    """An exchange between two foreign currencies (#49): the money given leaves its pool
    at the pool's average, as a withdrawal does, any part beyond the pool at its value
    (#47), and that cost moves into the pool of the money received; no FX gain is booked.
    Returns the cost carried, in the base. The fee is in the money's currency, the row's
    Currency: a Buy currency gives the amount and the fee, a Sell currency receives the
    amount less the fee."""
    qty, amount, fee = trade.quantity or 0, trade.amount or 0, trade.fee or 0
    if trade.kind is Kind.FX_BUY:
        got, gave = qty, amount + fee
    else:
        got, gave = amount - fee, qty
    gave_pool = out.pools.setdefault(gave_cur, Pool())
    carried = gave * _base_rate(trade, gave_cur, gave_pool, base, day_rate)
    _spend(gave_pool, gave, carried, out.totals)
    got_pool = out.pools.setdefault(got_cur, Pool())
    got_pool.units = _settled(got_pool.units + got)
    got_pool.basis_krw += carried
    out.cash[gave_cur] = out.cash.get(gave_cur, 0) - gave
    out.cash[got_cur] = out.cash.get(got_cur, 0) + got
    return carried


def _base_rate(trade: Trade, cur: str, pool: Pool, base: str, day_rate: float | None) -> float:
    """The rate a row that is no exchange with the base is valued at. Money coming in takes
    its day's rate, else the average of the currency held; money going out takes the
    average, and its day's rate only with none held (#47's order, ③ from #50)."""
    if cur == base:
        return 1
    average = pool.basis_krw / pool.units if pool.units > 0 else None
    # Interest charged (typed below zero) or a sale its fee outweighs takes money out.
    comes_in = trade.kind in _INFLOW and net_money(trade) >= 0  # 0: all of a dividend was tax
    order = (day_rate, average) if comes_in else (average, day_rate)
    for rate in order:
        if rate is not None:
            return rate
    msg = f"{trade.day} {trade.kind}: the base value depends on today's rate"
    raise ValueError(msg)


def net_money(trade: Trade) -> float:
    """The money the trade moves in its currency: a buy's fee added, others' taken off.

    A buy's or a sale's amount is its total before fees (#47), not a price per share."""
    kind, amount, fee = trade.kind, trade.amount or 0, trade.fee or 0
    if kind is Kind.BUY:
        return amount + fee
    if kind in (Kind.SELL, Kind.DIVIDEND, Kind.INTEREST):
        return amount - fee
    return amount


def _hold(trade: Trade, net: float, worth: float, out: Result) -> None:
    """Change the code's position for a buy or a sale, and book a sale's realised gain."""
    held = out.positions.setdefault(trade.code or "", Position())
    qty = trade.quantity or 0
    if trade.kind is Kind.BUY:
        held.quantity += qty
        held.cost += net
        held.cost_krw += worth
        return
    part = min(1, qty / held.quantity) if held.quantity > 0 else 1  # none held: all goes
    out.totals.realized += worth - held.cost_krw * part
    held.quantity -= qty
    held.cost *= 1 - part
    held.cost_krw *= 1 - part


def _move_cash(trade: Trade, cur: str, pool: Pool, out: Result, net: float, worth: float,
               base: str) -> None:  # fmt: skip
    inflow = trade.kind in _INFLOW
    out.cash[cur] = out.cash.get(cur, 0) + (net if inflow else -net)
    if cur == base:
        return
    if inflow:
        pool.units = _settled(pool.units + net)
        pool.basis_krw += worth
    else:
        _spend(pool, net, worth, out.totals)


def _convert_shortfall(trade: Trade, cur: str, pool: Pool, out: Result, base: str,
                       today: Mapping[str, float] | None,
                       day_rate: float | None) -> None:  # fmt: skip
    """A buy spending more of a currency than is held first converts the rest from the
    base (#47, the integrated-margin case) at its day's rate, or today's when that day has
    none (#50, decided 2026-12-13), so the buy leaves the currency at zero: one already
    below zero is brought back too."""
    short = _settled(net_money(trade) - pool.units)
    if short <= 0 or net_money(trade) <= 0:  # a buy of 0 spends nothing, so converts nothing
        return
    rate = (today or {}).get(cur) if day_rate is None else day_rate
    if rate is None:
        msg = f"{trade.day} {trade.kind}: the shortfall depends on today's rate"
        raise ValueError(msg)
    worth = short * rate
    out.cash[base] = out.cash.get(base, 0) - worth
    out.cash[cur] = out.cash.get(cur, 0) + short
    pool.units = net_money(trade)
    pool.basis_krw += worth


def _settle(trade: Trade, cur: str, pool: Pool, out: Result, base: str,
            today: Mapping[str, float] | None, day_rate: float | None) -> float:  # fmt: skip
    """Move the trade's money in the cash order and return its worth in the base; the
    holdings take a buy's or a sale's worth in their own order (`calculate`)."""
    kind = trade.kind
    if kind is Kind.SPLIT:  # moves no money, so needs no rate
        return 0
    net = net_money(trade)
    if kind is Kind.BUY and cur != base:
        _convert_shortfall(trade, cur, pool, out, base, today, day_rate)
    rate = _base_rate(trade, cur, pool, base, day_rate)
    worth = net * rate  # in the base
    totals = out.totals
    if kind in (Kind.DEPOSIT, Kind.WITHDRAWAL):
        totals.net_in += worth if kind is Kind.DEPOSIT else -worth
    if kind in (Kind.DIVIDEND, Kind.INTEREST):
        totals.income += worth
        totals.tax += (trade.fee or 0) * rate
    if kind is Kind.FEE:
        totals.fees += worth
    _move_cash(trade, cur, pool, out, net, worth, base)
    return worth


def _return_capital(trade: Trade, worth: float, out: Result) -> None:
    """Money back from a code lowers its cost, not income (#75). Its worth in the base less
    the base cost removed is a realised gain, as a sale's is: the part beyond the cost left,
    and the difference between its rate and the cost's (#50, decided 2026-12-13)."""
    held = out.positions.get(trade.code or "", Position())  # not held: no position is made
    amount = trade.amount or 0
    if amount <= 0:
        return
    take = min(amount, held.cost) if held.cost > 0 else 0
    gone = held.cost_krw * take / held.cost if take else 0
    out.totals.realized += worth - gone
    held.cost_krw -= gone
    held.cost -= take


def _credit(out: Result, account: str, delta: Mapping[str, float], where: str) -> None:
    """Add `delta` to an account's `where` ("cash" or "quantity").

    Cash below DUST is zero. Shares are not: the sheet adds an account's shares up and
    rounds them to 8 places, with no DUST (#426)."""
    book = getattr(out.accounts.setdefault(account, Account()), where)
    for key, change in delta.items():
        if change:
            total = book.get(key, 0) + change
            book[key] = _settled(total) if where == "cash" else round(total, 8) + 0


def _transfer(trade: Trade, cur: str, out: Result) -> None:
    """Move money (Currency, Amount) or shares (Code, Quantity) to the To account (#75).
    Nothing but the two accounts changes: a position and a pool are one across accounts. A
    row with no account on either side, one account for both, or nothing above zero to
    move moves nothing."""
    to = trade.to_account
    if trade.code:
        what, key, amount = "quantity", trade.code, trade.quantity or 0
    else:
        what, key, amount = "cash", cur, trade.amount or 0
    if not trade.account or not to or to == trade.account or amount <= 0:
        return
    held = out.positions.get(key) if what == "quantity" else None
    if held and held.quantity > 0:
        out.moved_cost += amount * held.cost_krw / held.quantity
    _credit(out, trade.account, {key: -amount}, what)
    _credit(out, to, {key: amount}, what)


def share_of(value: float) -> float | None:
    """A typed ratio as a share from 0 to 1: `20.26%` is stored as 0.2026, and a plain
    number above 1 is a percentage, so 20.26 reads the same (#75). Below 0 or above a whole
    (100) is None: the row is no corporate action."""
    share = value / 100 if value > 1 else value
    return share if 0 <= share <= 1 else None


def _corporate(trade: Trade, out: Result) -> None:
    """A merger, a spin-off or a demerger (#75), in the row's own account (decided
    2026-12-07): part of the old stock's quantity and cost moves to the new stock, and what
    is received arrives in that account. No money moves and no gain is booked. A row with no
    old stock, the same stock as the new one, or none of it held in the account changes
    nothing. Cost moves as it is: both stocks are taken to be in one currency."""
    new, old = trade.code or "", trade.currency or ""
    mine = out.accounts.get(trade.account, Account()).quantity.get(old, 0)
    pos = out.positions.get(old)
    # Less than DUST held, in the account or in all, is none held, as on the sheet.
    if not new or not old or new == old or pos is None or pos.quantity < DUST or mine < DUST:
        return
    got, amount = trade.quantity or 0, trade.amount or 0
    if got <= 0 or amount <= 0:  # nothing received, or nothing given or moved
        return
    if trade.kind is Kind.MERGER:
        gone = min(amount, mine)
        moved = gone / pos.quantity
    elif (ratio := share_of(amount)) is None:
        return
    elif trade.kind is Kind.SPIN_OFF:
        gone, moved = 0.0, ratio * mine / pos.quantity
    else:  # a demerger: the old quantity and its cost both shrink by the ratio
        gone = ratio * mine
        moved = gone / pos.quantity
    # An account's share can pass all that is held, after another account sold or sent more
    # than it had: an action gives up, and moves the cost of, at most all (decided 2026-12-07).
    gone, moved = min(gone, pos.quantity), min(moved, 1)
    if gone and pos.quantity - gone < DUST:
        # What would leave less than DUST of the code gives up all of it, and all its cost,
        # as the sheet does (`IF(h-w<DUST,h,w)`, #426).
        gone, moved = pos.quantity, 1
    cost, cost_krw = pos.cost * moved, pos.cost_krw * moved
    pos.quantity = _settled(pos.quantity - gone)
    closed = pos.quantity == 0
    pos.cost = 0.0 if closed else pos.cost - cost
    pos.cost_krw = 0.0 if closed else pos.cost_krw - cost_krw
    arrived = out.positions.setdefault(new, Position())
    arrived.quantity += got
    arrived.cost += cost
    arrived.cost_krw += cost_krw
    _credit(out, trade.account, {old: -gone, new: got}, "quantity")


def _keyed(trades: Iterable[Trade]) -> list[Trade]:
    """The trades with their codes, and a corporate action's old stock, as the sheet keys them."""
    return [replace(t, code=normal_code(t.code),
                    currency=normal_code(t.currency) if t.kind in CORPORATE_KINDS else t.currency)
            for t in trades]  # fmt: skip


#: Rows whose currency is not their code's: an exchange's code is a currency and its currency
#: the money's; a corporate action's currency is the old stock.
_NOT_THE_CODES = FX_KINDS | CORPORATE_KINDS


def code_currencies(trades: Iterable[Trade]) -> dict[str, str | None]:
    """Each stock's currency, None when it is unknown.

    A currency written on a code's rows holds for every row of that code; written
    on several, the bottom row on the sheet wins (the ticker table's rule), whatever
    the dates. A code with none written and none guessed takes the currency of the old
    stock its bottom corporate action names, if that one's is written or guessed (#75).
    """
    rows = _keyed(trades)
    written = {t.code: t.currency for t in rows if t.currency and t.kind not in _NOT_THE_CODES}
    # The sheet looks the old stock up among the codes of the rows, so one with no row gives none.
    own = {t.code: written.get(t.code) or guess(t.code)
           for t in rows if t.code and t.kind not in FX_KINDS}  # fmt: skip
    old = {t.code: t.currency for t in rows
           if t.kind in CORPORATE_KINDS and t.code and t.currency}  # fmt: skip
    return {code: cur or own.get(old.get(code, "")) for code, cur in own.items()}


def _as_the_sheet_reads(trades: Iterable[Trade]) -> list[Trade]:
    """Codes keyed as the sheet keys them, each row of a stock carrying its currency."""
    rows = _keyed(trades)
    known = code_currencies(rows)
    return [replace(t, currency=known[t.code]) if t.code and t.kind not in _NOT_THE_CODES else t
            for t in rows]  # fmt: skip


#: One day's trades in two orders (#47 piece 11a, decided 2026-12-05). Cash counts money
#: coming in first, so that a sale pays for a buy of the same day; a Buy currency (money
#: into that currency) comes before a Sell currency (decided the same day), as a buy before
#: a sale in the holdings. Holdings count a split, then buys, then sells, so that a code
#: bought and sold on one day never goes below zero. An exchange with the base moves one
#: foreign currency and the base, which keeps no average, so the order of different
#: currencies' exchanges changes nothing. An exchange between two foreign currencies (#49)
#: comes between the two, whichever word it is written with (`BETWEEN_PLACE`, decided
#: 2026-12-06): money comes from the base into a currency first, is converted, and goes
#: back to the base last. Such exchanges go by their row, or their Order number.
CASH_ORDER: tuple[Kind, ...] = (
    Kind.DEPOSIT, Kind.DIVIDEND, Kind.INTEREST, Kind.SPLIT, Kind.SELL, Kind.FX_BUY,
    Kind.FX_SELL, Kind.BUY, Kind.WITHDRAWAL,
)  # fmt: skip
#: A type that takes another's place in `CASH_ORDER` (#75): the sheet's cash key has ten
#: places and they are taken. A fee and a money transfer go out as a withdrawal does, a
#: return of capital comes in as interest does; among rows of one place the row decides.
SHARES_PLACE: dict[Kind, Kind] = {
    Kind.FEE: Kind.WITHDRAWAL,
    Kind.TRANSFER: Kind.WITHDRAWAL,
    Kind.RETURN_OF_CAPITAL: Kind.INTEREST,
}
#: A return of capital lowers the cost after the day's buys and before its sales; a share
#: transfer moves what the day's buys brought, before its sales (#75).
HOLDINGS_ORDER: tuple[Kind, ...] = (Kind.SPLIT, Kind.BUY, Kind.RETURN_OF_CAPITAL,
                                    Kind.TRANSFER, Kind.MERGER, Kind.SPIN_OFF, Kind.DEMERGER,
                                    Kind.SELL)  # fmt: skip
#: An exchange between two foreign currencies' place in `CASH_ORDER`: after Buy currency,
#: before Sell currency. The sheet's cash key gives it the place after Buy currency and
#: moves every later type one place on (#49), which orders the rows the same way.
BETWEEN_PLACE = CASH_ORDER.index(Kind.FX_BUY) + 0.5


def order_key(trade: Trade, row: int, ranks: tuple[Kind, ...],
              base: str = "KRW") -> tuple[date, int, int, float, int]:  # fmt: skip
    """Where the trade falls: its date, then a row with an Order number before the others
    by that number, then its type's place in `ranks`, then its row. In the cash order, an
    exchange between two foreign currencies takes `BETWEEN_PLACE`."""
    numbered = trade.order is not None
    kind = SHARES_PLACE.get(trade.kind, trade.kind) if ranks == CASH_ORDER else trade.kind
    rank: float = ranks.index(kind) if kind in ranks else len(ranks)
    if ranks == CASH_ORDER and between(trade, base) is not None:
        rank = BETWEEN_PLACE
    if ranks == HOLDINGS_ORDER and trade.kind in CORPORATE_KINDS:
        rank = ranks.index(Kind.MERGER)  # the three share a place: the row decides (#75)
    return trade.day, 0 if numbered else 1, trade.order or 0, rank, row


def one_name_per_account(trades: Iterable[Trade]) -> list[Trade]:
    """Account names as the sheet reads them (#75, decided 2026-12-07): outer and doubled
    spaces removed, and names that differ only in case are one account, spelled as its
    first row has it, the Account column before the To column of the transfers."""
    rows = list(trades)

    def tidy(name: str | None) -> str:
        return re.sub(" +", " ", name or "").strip(" ")

    first: dict[str, str] = {}

    def spelled(name: str | None) -> str:
        return first.get(tidy(name).lower(), tidy(name))

    # Only the To column of a transfer that moves names an account, as the sheet's list
    # reads it.
    to = [t.to_account for t in rows
          if t.kind is Kind.TRANSFER and t.account
          and ((t.quantity if t.code else t.amount) or 0) > 0]  # fmt: skip
    for name in [t.account for t in rows] + to:
        first.setdefault(tidy(name).lower(), tidy(name))
    return [replace(t, account=spelled(t.account), to_account=spelled(t.to_account) or None)
            for t in rows]  # fmt: skip


def calculate(trades: Iterable[Trade], base: str = "KRW",
              today: Mapping[str, float] | None = None,
              dated: DatedRates | None = None,
              until: date | None = None) -> Result:  # fmt: skip
    """Run the trades in date order and return what they decide, in `base`.

    With `until`, only those up to that day, each read as with all of them: a currency
    written on a later row holds for a code's earlier ones too (#50).

    One day's trades are run in two orders (`order_key`): the money in `CASH_ORDER`, the
    holdings in `HOLDINGS_ORDER`; a buy or a sale is worth in the holdings what the cash
    order made it. Where a row sits on its day does not change a result, but between rows
    of one type, and numbered rows go first.

    Every currency but `base` is foreign: it is held as a pool carrying its cost
    in `base`. `dated` is each foreign currency's past rates into `base` (`rate_on`), which
    money coming in, money going out with none held and a buy's shortfall take (#50);
    without it the average held values every row, as before #50. `today` is each one's rate
    today, read only for a buy's shortfall on a day with no dated rate. Raises ValueError
    for a foreign trade, not an exchange with the base, whose base value depends on
    today's rate and is not given: a buy beyond what is held, or another trade, an exchange
    between two foreign currencies included, with none of the currency it spends or brings
    held, when its day has no dated rate.
    """
    out = Result(base=base)
    rows = _kept_rows(trades, base, until)
    for row, trade, cur in sorted(rows, key=lambda r: order_key(r[1], r[0], CASH_ORDER, base)):
        _move_money(row, trade, cur, out, today, dated)
    for row, trade, cur in sorted(rows, key=lambda r: order_key(r[1], r[0], HOLDINGS_ORDER)):
        _move_shares(row, trade, cur, out)
    return out


def _kept_rows(
    trades: Iterable[Trade], base: str, until: date | None
) -> list[tuple[int, Trade, str]]:
    """The trades the calculation runs, each with its row number and its currency."""
    return [(row, t, cur) for row, t in enumerate(_as_the_sheet_reads(one_name_per_account(trades)))
            if (cur := "" if t.kind in CORPORATE_KINDS else currency_of(t, base))
            is not None
            # unknown currency or wrong quantity: left out; a corporate action has no currency
            and not wrong_quantity(t)
            and (until is None or t.day <= until)]  # fmt: skip


def _move_money(row: int, trade: Trade, cur: str, out: Result,
                today: Mapping[str, float] | None, dated: DatedRates | None) -> None:  # fmt: skip
    """The first pass over a row, in the cash order: what it does to the money and the pools,
    and what it is worth (`out.worth`)."""
    base, worth = out.base, out.worth
    if trade.kind in CORPORATE_KINDS:  # moves no money; its shares move below
        worth[row] = 0
        return
    if trade.kind is Kind.TRANSFER:  # money moves between accounts, shares below
        worth[row] = 0
        if not trade.code:
            _transfer(trade, cur, out)
        return
    cash_before = dict(out.cash)
    if (legs := between(trade, base)) is not None:
        worth[row] = _convert(trade, *legs, out, base, rate_on(dated, legs[1], trade.day))
    else:
        pool = out.pools.setdefault(cur, Pool())
        if trade.kind in FX_KINDS:
            _exchange(trade, cur, pool, out, base)
            worth[row] = trade.amount or 0
        else:
            day_rate = rate_on(dated, cur, trade.day)
            worth[row] = _settle(trade, cur, pool, out, base, today, day_rate)
    # The account gets what the row did to the cash in all.
    _credit(out, trade.account,
            {c: v - cash_before.get(c, 0) for c, v in out.cash.items()}, "cash")  # fmt: skip


def _move_shares(row: int, trade: Trade, cur: str, out: Result) -> None:
    """The second pass over a row, in the holdings order: what it does to the shares and
    their cost, worth what the first pass made it."""
    code = trade.code or ""
    quantity_before = out.positions.get(code, Position()).quantity
    if trade.kind is Kind.SPLIT:
        out.positions.setdefault(code, Position()).quantity += trade.quantity or 0
    elif trade.kind in (Kind.BUY, Kind.SELL):
        _hold(trade, net_money(trade), out.worth[row], out)
    elif trade.kind is Kind.RETURN_OF_CAPITAL:
        _return_capital(trade, out.worth[row], out)
    elif trade.kind is Kind.TRANSFER and code:
        _transfer(trade, cur, out)
    elif trade.kind in CORPORATE_KINDS:
        _corporate(trade, out)
    if trade.kind in (Kind.SPLIT, Kind.BUY, Kind.SELL):
        change = out.positions[code].quantity - quantity_before
        _credit(out, trade.account, {code: change}, "quantity")
