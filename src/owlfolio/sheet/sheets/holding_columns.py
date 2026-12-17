"""What each column of `owl_holdings` holds (#155): the one list that `owlfolio layout --json`
carries and `docs/builder/app-contract.md` tables, so the two cannot drift.

The app reads `owl_holdings` by column position. A column's meaning, order or number changing
raises the contract's version; rewording an `about` does not.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final


@dataclass(frozen=True)
class Column:
    """One column of the block: its letter, the unit of what it holds, whether a row in use
    can leave it empty, and what it holds."""

    col: str
    unit: str
    empty: bool
    about: str


#: The units, and what each means. The code's currency is the one in column C.
UNITS: Final = {
    "text": "text",
    "count": "a number of units held",
    "code's currency": "money in the currency of column C",
    "base currency": "money in the base currency (`owl_base_currency`)",
    "fraction": "a share, 0.12 for 12%",
    "rate": "a rate into the base currency",
    "rank": "a whole number, 1 the first, 0 for none",
    "flag": "1 or 0",
    "date": "a date",
    "none": "nothing: the column is reserved",
}

_RESERVED = "reserved, always empty"
# fmt: off
COLUMNS: Final[tuple[Column, ...]] = (
    Column("A", "text", False, "the code as written on the trades; a row with a code is in use, "
           "one without is empty except AB and AJ, which are 0"),
    Column("B", "text", False, "the name: the one typed in the settings, else Google's, else "
           "the code"),
    Column("C", "text", True, "the code's currency; empty when it cannot be told"),
    Column("D", "text", False, "the asset class, in the build's language"),
    Column("E", "code's currency", True, "the manual price typed in the settings; empty "
           "without one"),
    Column("F", "count", False, "the quantity held now; 0 for a code sold out"),
    Column("G", "code's currency", False, "the average cost of a unit held; 0 when none is held"),
    Column("H", "code's currency", False, "the price used: the manual price, else Google's, else "
           "the saved price, else 0; 0 for a held code of known currency is what "
           "`owl_holding_no_quote` marks, a typed price of 0 not"),
    Column("I", "fraction", True, "today's change from Google; empty while a manual price is "
           "typed and without a quote"),
    Column("J", "fraction", True, "where the price lies between the 52-week low and high, 0 to 1 "
           "inside the range; empty while a manual price is typed, without a quote, a low and a "
           "high, and when they are equal"),
    Column("K", "code's currency", False, "the cost of what is held now"),
    Column("L", "code's currency", False, "the value: quantity times the price used"),
    Column("M", "code's currency", False, "the value less the cost"),
    Column("N", "fraction", False, "M over the cost; 0 when the cost is 0"),
    Column("O", "rate", False, "the rate of the code's currency into the base; 1 when it has none"),
    Column("P", "base currency", False, "the cost of what is held now"),
    Column("Q", "base currency", False, "the value: L times O"),
    Column("R", "base currency", False, "the value less the cost"),
    Column("S", "fraction", False, "R over P; 0 when P is 0"),
    Column("T", "none", True, _RESERVED),
    Column("U", "fraction", False, "Q over the sum of Q"),
    Column("V", "none", True, _RESERVED),
    Column("W", "base currency", False, "today's change of the value; 0 without a change"),
    Column("X", "base currency", False, "the gain made on sales"),
    Column("Y", "base currency", False, "dividends and interest received"),
    Column("Z", "base currency", False, "the total gain: R plus X plus Y"),
    Column("AA", "none", True, _RESERVED),
    Column("AB", "rank", False, "the rank by value Q, 1 the largest, ties in row order; 0 when "
           "Q is not above 0 (a code sold out included)"),
    Column("AC", "code's currency", True, "the 52-week low from Google; empty while a manual "
           "price is typed and without a quote"),
    Column("AD", "code's currency", True, "the 52-week high from Google; empty while a manual "
           "price is typed and without a quote"),
    Column("AE", "text", False, "the code as asked of Google"),
    Column("AF", "code's currency", True, "Google's live price; empty while a manual price is "
           "typed and when Google has none"),
    Column("AG", "code's currency", True, "the saved price, written by the app "
           "(`owl_saved_prices`)"),
    Column("AH", "date", True, "the day the price was saved, written by the app"),
    Column("AI", "text", True, "the code the price was saved for, written by the app"),
    Column("AJ", "flag", False, "1 when the saved price is the price used: no manual price, no "
           "live price, AI is the code in A and AG is a number; else 0"),
    Column("AK", "none", True, _RESERVED),
    Column("AL", "base currency", False, "dividends, not interest, dated from 12 months ago on"),
)
# fmt: on


def described() -> dict[str, dict[str, object]]:
    """The list as `layout --json` prints it: by column letter, in order."""
    return {c.col: {"about": c.about, "unit": c.unit, "empty": c.empty} for c in COLUMNS}


def table() -> list[str]:
    """The list as the document tables it, one line per column."""
    return [f"| {c.col} | {c.unit} | {'yes' if c.empty else 'no'} | {c.about} |" for c in COLUMNS]
