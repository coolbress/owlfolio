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
from typing import Final, NamedTuple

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

#: The currencies Google Finance answers for a code in a minor unit, each with the currency
#: it is a part of and how many of it make one: `GBX` 100 to the pound (#93). Only units
#: read in Google Sheets are here (2026-12-09: London shares `GBX`, Johannesburg `ZAC`, Tel
#: Aviv `ILA`; a London ETF answered `GBP` or `USD`). The sheet compares the unit exactly,
#: case included, and takes the major currency with the price, the 52-week low and the
#: 52-week high divided by the count. Any other answer is the currency as it is.
MINOR_UNITS: Final = (
    ("GBX", "GBP", 100),
    ("ZAC", "ZAR", 100),
    ("ILA", "ILS", 100),
)

_base: ContextVar[str] = ContextVar("base", default="KRW")


def guess_formula(code: str) -> str:
    """`guess` as formula text: `code` is a cell or a range; the currency, or "" for none."""
    guessed = '""'
    for pattern, cur in reversed(GUESSES):
        guessed = f'IF(REGEXMATCH({code},"{pattern}"),"{cur}",{guessed})'
    return guessed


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
    """Formula text showing a rate `value` as `rate_way` gives it (1 or more) inside a
    sentence: one decimal in `WHOLE_RATES` (1,450.3 won); elsewhere two, as the tables
    show it (1.08 for the euro in dollars)."""
    return f'TEXT({value},"{"#,##0.0" if _base.get() in WHOLE_RATES else "#,##0.00"}")'


#: The pair shown per 100 of its first currency, as banks quote it (#47): 100 JPY = 930 KRW.
PER_100: Final = ("JPY", "KRW")


class RateWay(NamedTuple):
    """How a rate into the base is shown (#47), each part formula text: `n` of `left` is
    `value` of `right`."""

    n: str
    left: str
    value: str
    right: str


def shown_rate(
    code: str, base: str, rate: float, by: float | None = None
) -> tuple[int, str, float, str]:
    """The rule `rate_way` writes as a formula, for a rate `rate` of `code` into `base`: the
    won and the yen per 100 JPY; otherwise the direction that is 1 or more, decided by
    `by` (today's rate, so an average reads the way today's does) or, when that is 0 or
    not given, by `rate` itself. No rate (0 or less) is shown as it is."""
    if rate <= 0:
        return 1, code, rate, base
    if {code, base} == set(PER_100):
        return 100, PER_100[0], 100 * rate if base == PER_100[1] else 100 / rate, PER_100[1]
    if (by if by else rate) >= 1:
        return 1, code, rate, base
    return 1, base, 1 / rate, code


def rate_way(code: str, value: str, by: str | None = None) -> RateWay:
    """`shown_rate` as formula text, for the base being built: `code` is the currency's
    cell, `value` its rate into the base, `by` today's rate of it."""
    base = _base.get()
    up = f"IF(N({by})>0,{by},{value})>=1" if by else f"{value}>=1"
    way = RateWay("1", f'IF({up},{code},"{base}")', f"IF({up},{value},1/{value})",
                  f'IF({up},"{base}",{code})')  # fmt: skip
    if base in PER_100:
        per = f'{code}="{PER_100[0] if base == PER_100[1] else PER_100[1]}"'
        hundred = f"100*{value}" if base == PER_100[1] else f"100/{value}"
        way = RateWay(f"IF({per},100,1)", f'IF({per},"{PER_100[0]}",{way.left})',
                      f"IF({per},{hundred},{way.value})",
                      f'IF({per},"{PER_100[1]}",{way.right})')  # fmt: skip
    # No rate (0 or less): all four parts as they are, under one condition, so the pair
    # never reads flipped (`1 KRW = 0.00 USD`, #426).
    none = f"N({value})<=0"
    return RateWay(
        way.n if way.n == "1" else f"IF({none},1,{way.n})",
        f"IF({none},{code},{way.left})",
        f"IF({none},{value},{way.value})",
        f'IF({none},"{base}",{way.right})',
    )


def rate_sentence(code: str, value: str, by: str | None = None) -> str:
    """Formula text for "1 USD = 1,400.00 KRW" (#47), from `rate_way`'s parts."""
    way = rate_way(code, value, by)
    return f'{way.n}&" "&{way.left}&" = "&TEXT({way.value},"#,##0.00")&" "&{way.right}'


def check_base(code: str) -> str:
    """`code` when it is one of `BASES`; otherwise a ValueError naming the choices."""
    if code not in BASES:
        msg = f"unknown base currency {code!r}: use one of {', '.join(BASES)}"
        raise ValueError(msg)
    return code
