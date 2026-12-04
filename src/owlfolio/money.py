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
#: The currency today's rate goes through when Google has no direct pair (#47): a rate
#: into it and one from it to the base, multiplied.
BRIDGE: Final = "USD"
#: How many decimals money in each base shows. Display only: no calculation rounds.
DECIMALS: Final = {"KRW": 0, "USD": 2, "JPY": 0, "EUR": 2}

#: A code's currency where its form makes it near certain (#38), the first pattern that
#: matches the code (upper case, as the sheet keys it) winning: a plain ticker is the US
#: form, one to five letters with no exchange prefix, a share class (`.B`, `-B`) allowed.
#: Any other code is not guessed: `TSE:` is Toronto, not Tokyo, London lines are often
#: quoted in pence, and `KODEX 200` or `7203.T` is no US ticker.
GUESSES: Final = (
    ("^(KRX|KOSDAQ):", "KRW"),
    ("^TYO:", "JPY"),
    ("^(NYSE|NASDAQ|NYSEARCA|NYSEAMERICAN):", "USD"),
    ("^[A-Z]{1,5}([.-][A-Z])?$", "USD"),
)

_base: ContextVar[str] = ContextVar("base", default="KRW")


def guess(code: str) -> str | None:
    """The currency `GUESSES` gives `code`, or None."""
    return next((cur for pattern, cur in GUESSES if re.search(pattern, code)), None)


#: Marks a number format as a rate into the base, `1 foreign = ? base`, for `shown`.
RATE_MARK: Final = "≈"
#: Bases in which every currency on the list (`labels.CURRENCIES`) is worth more than one
#: unit of the base, so a rate never falls below 1 and two decimals always read (#95). In
#: any other base a rate below 1 (1 KRW = 0.000757 USD) shows up to six decimals instead
#: of `0.00`. A currency added to the list may change this: a test names the list.
WHOLE_RATES: Final = frozenset({"KRW"})
#: A rate below 1, as a format section and as `TEXT`'s format: two to six decimals.
SMALL_RATE: Final = "0.00####"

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
    Google Sheets cannot vary a format by row (#38). A rate into the base (`RATE_MARK`
    first) gets conditions in a base where it can be below 1 (`rate_format`).
    """
    if fmt.startswith(RATE_MARK):
        return rate_format(fmt.removeprefix(RATE_MARK))
    places = DECIMALS[_base.get()]
    return _WHOLE.sub("#,##0" + ("." + "0" * places if places else ""), fmt)


def rate_format(fmt: str) -> str:
    """A rate's format `fmt` (`#,##0.00`, or with a negative and a `"-"` zero section) as
    the base shows it: unchanged in `WHOLE_RATES`; otherwise a rate below 1 shows with
    `SMALL_RATE` and zero keeps its own section, if `fmt` has one. A format holds at most
    two conditions, so the negative section goes: a rate below zero, only ever a typing
    mistake, shows with `SMALL_RATE`."""
    if _base.get() in WHOLE_RATES:
        return fmt
    sections = fmt.split(";")
    zero = f"[=0]{sections[2]};" if len(sections) > 2 else ""
    return f"{zero}[<1]{SMALL_RATE};{sections[0]}"


def rate_text(value: str) -> str:
    """Formula text showing the rate `value` inside a sentence: one decimal in
    `WHOLE_RATES` (1,450.3 won); elsewhere two decimals, as the tables show it (1.08 for
    the euro in dollars), and `SMALL_RATE` below 1."""
    if _base.get() in WHOLE_RATES:
        return f'TEXT({value},"#,##0.0")'
    return f'IF({value}<1,TEXT({value},"{SMALL_RATE}"),TEXT({value},"#,##0.00"))'


def check_base(code: str) -> str:
    """`code` when it is one of `BASES`; otherwise a ValueError naming the choices."""
    if code not in BASES:
        msg = f"unknown base currency {code!r}: use one of {', '.join(BASES)}"
        raise ValueError(msg)
    return code
