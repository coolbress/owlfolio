"""Formula building blocks: small pure functions that return formula text.

Every formula the sheets write is built from these, so a rule about how a
range is written (the sheet name on both halves, say) holds in one place.
"""

from __future__ import annotations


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
    """The code as the sheet keys it: trimmed, upper case, a six-digit code made KRX:code.

    `raw` may be a range inside an array formula, so 005930 and KRX:005930 are one key.
    """
    code = f"TRIM({raw})"
    return f'IF(REGEXMATCH({code}&"","^[0-9]{{6}}$"),"KRX:"&{code},UPPER({code}))'


def any_of(column: str, *values: str) -> str:
    """1 where `column` equals any of `values`, as one array-friendly test."""
    if not values:
        msg = "any_of needs at least one value"
        raise ValueError(msg)
    return "(" + "+".join(f'({column}="{text(v)}")' for v in values) + ">0)"


def text(value: str) -> str:
    """`value` ready to sit between a formula's double quotes."""
    return value.replace('"', '""')
