"""Formula building blocks: small pure functions that return formula text.

Every formula the sheets write is built from these, so a rule about how a
range is written (the sheet name on both halves, say) holds in one place.
"""

from __future__ import annotations

import re
from collections.abc import Callable


class Later:
    """Formula text made where it is used, not when its module loads: it depends on the
    build, such as other sheets' names in the language being built (#36) or the base's
    decimals (#38)."""

    def __init__(self, make: Callable[[], str]) -> None:
        self.make = make

    def __str__(self) -> str:
        return self.make()

    def __format__(self, spec: str) -> str:
        return format(self.make(), spec)


def joined(words: str, **parts: str) -> str:
    """`words` as formula text: its text quoted, each `{name}` place the formula `parts`
    gives it, joined with `&`. Lets a language put the places in its own order."""
    pieces = re.split(r"\{(\w+)\}", words)
    return "&".join(parts[p] if i % 2 else f'"{p}"' for i, p in enumerate(pieces) if p)


def sheet(name: str) -> str:
    """The prefix that points at another sheet: `'name'!`, a quote in it doubled."""
    return "'" + name.replace("'", "''") + "'!"


def down(col: str, first: int, on: str = "", last_col: str | None = None) -> str:
    """Column `col` from row `first` to the end of the sheet, growing with it.

    Google Sheets' `A5:A` means the same, but an xlsx carrying it fails on
    import, so INDEX finds the end. `on` is a `sheet()` prefix, empty for the
    formula's own sheet; it goes on both halves of the range, because Google
    Sheets puts an unprefixed half on the formula's own sheet and refuses the
    range ("Range can only reference one sheet"). `last_col` widens the range
    to several columns.
    """
    end = last_col or col
    return f"{on}${col}${first}:INDEX({on}${end}:${end},ROWS({on}${end}:${end}))"


def arr(body: str) -> str:
    """One array formula that fills a whole column from its first cell."""
    return f"=ARRAYFORMULA({body})"


def run(what: str, key: str, order: str, op: str = "<=") -> str:
    """Per-key running sum of `what` up to this row (`op` "<" for before it).

    SUMIFS does not spread its criteria row by row inside an array formula,
    so MAP computes one row at a time. `order` is the column that says what
    came first: a number unique to each row, smaller for earlier.
    """
    return f'MAP({key},{order},LAMBDA(k,r,IF(k="",0,SUMIFS({what},{key},k,{order},"{op}"&r))))'


def run_in(
    what: str, key: str, epoch: str, order: str, op: str = "<=", back: str | None = None
) -> str:
    """`run()` counting only rows of the same epoch.

    An epoch goes up each time a holding is used up. With `back`, a row whose
    `back` is 1 is read in the epoch before the one it starts.
    """
    want = "e-b" if back else "e"
    return (
        f"MAP({key},{epoch},{back or epoch},{order},LAMBDA(k,e,b,r,"
        f'IF(k="",0,SUMIFS({what},{key},k,{epoch},{want},{order},"{op}"&r))))'
    )


def normal_code(raw: str) -> str:
    """The code as the sheet keys it: trimmed and upper case, nothing more.

    `raw` may be a range inside an array formula.
    """
    return f"UPPER(TRIM({raw}))"


def any_of(column: str, *values: str) -> str:
    """1 where `column` equals any of `values`, as one array-friendly test.

    Two tests or more add up to a number; one alone is added to 0 to become one: in Google
    Sheets a TRUE or FALSE is greater than every number, so `(A="x")>0` is TRUE everywhere
    (#124's check message; the lint's `bool-number`)."""
    if not values:
        msg = "any_of needs at least one value"
        raise ValueError(msg)
    tests = "+".join(f'({column}="{text(v)}")' for v in values)
    return f"({'0+' if len(values) == 1 else ''}{tests}>0)"


def text(value: str) -> str:
    """`value` ready to sit between a formula's double quotes."""
    return value.replace('"', '""')
