"""The base currency: the one every total, cost and profit is in (#38).

A template is built for one base and keeps it: the base is written into the
sheet when it is built, never a cell the user edits, and every other currency
is foreign. The short list is tested; others are added on request, each with
its decimal rule, a benchmark and a sample.
"""

from __future__ import annotations

from typing import Final

#: The currencies a template can be built in, in the order `--base` lists them.
BASES: Final = ("KRW", "USD", "JPY", "EUR")


def check_base(code: str) -> str:
    """`code` when it is one of `BASES`; otherwise a ValueError naming the choices."""
    if code not in BASES:
        msg = f"unknown base currency {code!r}: use one of {', '.join(BASES)}"
        raise ValueError(msg)
    return code
