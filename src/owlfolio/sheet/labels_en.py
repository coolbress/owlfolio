"""The English words, one table per Korean table in `labels`, with the same keys.

A table not here yet is still Korean in an English build; the build stops when
a table here has a key more or less than its Korean one (#36). The keys are the
internal ids as text, so that this module needs nothing from `labels`.
"""

from __future__ import annotations

from ..trades import Kind

SHEET_NAMES: dict[str, str] = {
    "dashboard": "Dashboard",
    "input": "Input",
    "history": "Trade history",
    "holdings_view": "Holdings",
    "currency_view": "Currencies",
    "dividends": "Dividends",
    "rebalance": "Rebalance",
    "performance": "Performance",
    "guide": "Guide",
    "check": "Check",
    "trades": "Trade calc",
    "holdings": "Holding calc",
    "currencies": "Currency calc",
    "lists": "Rates and lists",
}

KIND_NAMES: dict[Kind, str] = {
    Kind.DEPOSIT: "Deposit",
    Kind.WITHDRAWAL: "Withdrawal",
    Kind.BUY: "Buy",
    Kind.SELL: "Sell",
    Kind.DIVIDEND: "Dividend",
    Kind.INTEREST: "Interest",
    Kind.FX_BUY: "Buy currency",
    Kind.FX_SELL: "Sell currency",
    Kind.SPLIT: "Split",
}

#: "Korean stocks" while the base currency is the won; #38 renames it with the base.
ASSET_CLASSES: dict[str, str] = {
    "home_stocks": "Korean stocks",
    "foreign_stocks": "Foreign stocks",
    "etf": "ETF",
    "bonds": "Bonds",
    "options": "Options",
    "other": "Other",
}
