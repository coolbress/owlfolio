"""The base currency: the one every total, cost and profit is in (#38).

A template is built for one base and keeps it: the base is written into the
sheet when it is built, never a cell the user edits, and every other currency
is foreign. The short list is tested; others are added on request, each with
its decimal rule, a benchmark and a sample.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Final

#: The currencies a template can be built in, in the order `--base` lists them.
BASES: Final = ("KRW", "USD", "JPY", "EUR")
#: How many decimals money in each base shows. Display only: no calculation rounds.
DECIMALS: Final = {"KRW": 0, "USD": 2, "JPY": 0, "EUR": 2}

_base: ContextVar[str] = ContextVar("base", default="KRW")
#: An amount with no decimals in a number format: `#,##0` not followed by `.` or a digit.
_WHOLE = re.compile(r"#,##0(?![.0-9])")


@contextmanager
def base_currency(code: str) -> Iterator[None]:
    """Show money in the base `code` inside this block (`shown`)."""
    token = _base.set(check_base(code))
    try:
        yield
    finally:
        _base.reset(token)


def base() -> str:
    """The base being built (`base_currency`), the won outside a build."""
    return _base.get()


def shown(fmt: str) -> str:
    """`fmt` with each whole amount given the decimals of the base being built.

    A whole amount (`#,##0`) in a number format is money in the base; an amount in a
    row's own currency, a price or a rate, already has two decimals and is kept, since
    Google Sheets cannot vary a format by row (#38).
    """
    places = DECIMALS[_base.get()]
    return _WHOLE.sub("#,##0" + ("." + "0" * places if places else ""), fmt)


def check_base(code: str) -> str:
    """`code` when it is one of `BASES`; otherwise a ValueError naming the choices."""
    if code not in BASES:
        msg = f"unknown base currency {code!r}: use one of {', '.join(BASES)}"
        raise ValueError(msg)
    return code
