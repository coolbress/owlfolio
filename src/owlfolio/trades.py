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
    """Every transaction type the calculation knows. The input sheet lists `SHEET_KINDS`."""

    DEPOSIT = "deposit"
    WITHDRAWAL = "withdrawal"
    BUY = "buy"
    SELL = "sell"
    DIVIDEND = "dividend"
    INTEREST = "interest"
    FX_BUY = "fx_buy"  # the base to a foreign currency
    FX_SELL = "fx_sell"  # a foreign currency back to the base
    SPLIT = "split"
    FEE = "fee"  # money out that counts as a cost (#75)
    TRANSFER = "transfer"  # money or shares from Account to To account (#75)
    RETURN_OF_CAPITAL = "return_of_capital"  # money in that lowers the code's cost (#75)
    # The corporate actions read like an exchange: Code the new stock received, Quantity
    # the shares received, Currency the old stock given up (#75).
    MERGER = "merger"  # Amount: the old shares given up; a ticker change has Quantity = Amount
    SPIN_OFF = "spin_off"  # Amount: the share of cost that moves; the old shares stay
    DEMERGER = "demerger"  # Amount: the ratio by which the old quantity and cost shrink


#: The types the workbook offers and its formulas calculate, in the order the input sheet
#: lists them. A type joins it when its formulas do (#75), so a person is never offered
#: one the sheet cannot calculate yet.
SHEET_KINDS: tuple[Kind, ...] = (
    Kind.DEPOSIT, Kind.WITHDRAWAL, Kind.BUY, Kind.SELL, Kind.DIVIDEND, Kind.INTEREST,
    Kind.FX_BUY, Kind.FX_SELL, Kind.SPLIT, Kind.FEE,
    Kind.TRANSFER, Kind.RETURN_OF_CAPITAL, Kind.MERGER, Kind.SPIN_OFF, Kind.DEMERGER,
)  # fmt: skip

FX_KINDS = frozenset({Kind.FX_BUY, Kind.FX_SELL})
#: The types whose Amount is money the totals take in (#372, decided 2026-12-11). Not a
#: transfer, which is in no total, a split, which has no amount, nor a corporate action,
#: whose Amount is shares or a ratio. A tuple: a formula lists them in this order.
MONEY_KINDS: tuple[Kind, ...] = (
    Kind.DEPOSIT, Kind.WITHDRAWAL, Kind.BUY, Kind.SELL, Kind.DIVIDEND, Kind.INTEREST,
    Kind.FX_BUY, Kind.FX_SELL, Kind.FEE, Kind.RETURN_OF_CAPITAL,
)  # fmt: skip
#: Rows whose Currency holds the old stock, not a currency, and which move no money.
CORPORATE_KINDS = frozenset({Kind.MERGER, Kind.SPIN_OFF, Kind.DEMERGER})


@dataclass(frozen=True)
class Trade:
    """One row of the input sheet's trade table (columns A to L, less the hidden B and D).

    `amount` is the money of the row in its currency: for a buy or a sale the
    executed total before fees and tax (#47), for a deposit, a withdrawal, a
    dividend or interest the amount. A currency exchange (#47) holds the currency
    bought or sold in `code`, the money's currency in `currency` (the base, or blank
    for it), the foreign amount in `quantity` and the money paid or received in
    `amount`. No row holds a rate (#47): a foreign row's base value comes from its
    day's rate or the currency held (#50). `to_account` is where a transfer goes (#75).
    `order` is the hidden Order column (B): a number puts the row before the other rows
    of its day, by that number (#47 piece 11a, #72). `id` is the hidden ID column (D, #70): `t`
    and 8 upper-case Crockford base32 characters, written by the app and read by no calculation.
    """

    day: date
    account: str
    kind: Kind
    code: str | None = None
    currency: str | None = None
    quantity: float | None = None
    amount: float | None = None
    fee: float | None = None
    to_account: str | None = None
    memo: str | None = None
    order: int | None = None
    id: str | None = None
