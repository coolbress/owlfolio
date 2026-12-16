"""Money in the base shows its currency's decimals: none for KRW and JPY, two for USD and
EUR, for display only (#38).

Seams: `money.shown` and `money.DECIMALS`, and blank builds saved and read back (number
formats and formulas). How Google Sheets shows a value under the format is not checked.
"""

from __future__ import annotations

import re

import pytest

from owlfolio.money import BASES, DECIMALS, base_currency, shown
from owlfolio.sheet.digest import cells
from shared_builds import Builds

WHOLE = re.compile(r"#,##0(?![.0-9])")


def test_every_base_has_a_decimal_rule() -> None:
    assert DECIMALS == {"KRW": 0, "USD": 2, "JPY": 0, "EUR": 2}
    assert tuple(DECIMALS) == BASES


@pytest.mark.parametrize(
    ("base", "money", "signed"),
    [
        ("KRW", '#,##0;-#,##0;"-"', "+#,##0;-#,##0;0"),
        ("JPY", '#,##0;-#,##0;"-"', "+#,##0;-#,##0;0"),
        ("USD", '#,##0.00;-#,##0.00;"-"', "+#,##0.00;-#,##0.00;0"),
        ("EUR", '#,##0.00;-#,##0.00;"-"', "+#,##0.00;-#,##0.00;0"),
    ],
)
def test_a_whole_amount_takes_the_bases_decimals(base: str, money: str, signed: str) -> None:
    with base_currency(base):
        assert shown('#,##0;-#,##0;"-"') == money
        assert shown("+#,##0;-#,##0;0") == signed
        # A price or a rate in a row's own currency keeps its two decimals, and a
        # percentage is no amount.
        assert shown('#,##0.00;-#,##0.00;"-"') == '#,##0.00;-#,##0.00;"-"'
        assert shown('0.0%;-0.0%;"-"') == '0.0%;-0.0%;"-"'


_FORMATS: dict[str, dict[str, str]] = {}


def formats(base: str, builds: Builds) -> dict[str, str]:
    """Each cell's number format and formula text in a blank English build in `base`,
    read once per base."""
    if base not in _FORMATS:
        wb = builds.read("en", base=base)
        _FORMATS[base] = {
            f"{ws.title}!{c.coordinate}": f"{c.number_format}\t{getattr(c.value, 'text', c.value)}"
            for ws in wb.worksheets for c in cells(ws)
        }  # fmt: skip
    return _FORMATS[base]


def test_a_two_decimal_base_leaves_no_whole_amount(builds: Builds) -> None:
    won = formats("KRW", builds)
    assert len([at for at, text in won.items() if WHOLE.search(text)]) > 100
    for base in ("USD", "EUR"):
        built = formats(base, builds)
        assert [at for at, text in built.items() if WHOLE.search(text)] == []
        changed = {at for at in won if won[at] != built[at] and WHOLE.search(won[at])}
        assert changed == {at for at in won if WHOLE.search(won[at])}


def test_a_whole_number_base_shows_amounts_as_the_won_does(builds: Builds) -> None:
    """Every format but a rate's: in the yen a rate can be below 1 (1 KRW is about
    0.11 JPY) and shows more decimals there (#95, `tests/test_rate_formats.py`)."""
    won, yen = formats("KRW", builds), formats("JPY", builds)
    rates = {at for at, text in yen.items() if "[<1]" in text.split("\t")[0]}
    assert len(rates) > 1000  # the input sheet's rate column and the rest
    # The header row has as many places as the base has indexes (#48): the won's has one
    # fewer, so its places sit in other columns (E to Y) than the yen's (#498).
    rates |= {f"Dashboard!{c}{r}" for c in "EFGHIJKLMNOPQRSTUVWXY" for r in (1, 2)}
    # The first two places, S&P 500's and NASDAQ's, are compared place by place.
    for in_won, in_yen in zip(("F2", "H2", "J2", "L2"), ("E2", "G2", "H2", "J2"), strict=True):
        ours, theirs = won[f"Dashboard!{in_won}"], yen[f"Dashboard!{in_yen}"]
        assert ours.split("\t")[0] == theirs.split("\t")[0]
    assert {at: text.split("\t")[0] for at, text in won.items() if at not in rates} == {
        at: text.split("\t")[0] for at, text in yen.items() if at not in rates
    }
