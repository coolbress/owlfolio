"""A trade as the input sheet records it, independent of how the sheet shows it.

`Kind` names each transaction type by an internal id; the words the sheet
writes for them live with the sheet's labels, so the calculation model and the
tests never depend on the display language.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import StrEnum


class Kind(StrEnum):
    """The nine transaction types, in the order the input sheet lists them."""

    DEPOSIT = "deposit"
    WITHDRAWAL = "withdrawal"
    BUY = "buy"
    SELL = "sell"
    DIVIDEND = "dividend"
    INTEREST = "interest"
    FX_BUY = "fx_buy"  # won to a foreign currency
    FX_SELL = "fx_sell"  # a foreign currency back to won
    SPLIT = "split"


FX_KINDS = frozenset({Kind.FX_BUY, Kind.FX_SELL})


@dataclass(frozen=True)
class Trade:
    """One row of the input sheet's trade table (columns A to L, less the hidden B and D).

    `quantity` is the foreign amount for a currency exchange; `price` is the
    exchange rate for one, and the amount for a deposit, a withdrawal, a
    dividend or interest. `rate` is the optional won rate the trade used.
    """

    day: date
    account: str
    kind: Kind
    code: str | None = None
    currency: str | None = None
    quantity: float | None = None
    price: float | None = None
    fee: float | None = None
    rate: float | None = None
    memo: str | None = None
