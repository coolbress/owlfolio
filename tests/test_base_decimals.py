"""Money in the base shows its currency's decimals: none for KRW and JPY, two for USD and
EUR, for display only (#38).

Seams: `money.shown` and `money.DECIMALS`, and blank builds saved and read back (number
formats and formulas). How Google Sheets shows a value under the format is not checked.
"""

from __future__ import annotations

import re

import pytest
from openpyxl import load_workbook

from owlfolio.money import BASES, DECIMALS, base_currency, shown
from owlfolio.sheet.workbook import build_workbook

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


def formats(base: str, tmp_path_factory: pytest.TempPathFactory) -> dict[str, str]:
    """Each cell's number format and formula text in a blank English build in `base`."""
    path = tmp_path_factory.mktemp(base) / "blank.xlsx"
    build_workbook(lang="en", base=base).save(path)
    wb = load_workbook(path)
    return {f"{ws.title}!{c.coordinate}": f"{c.number_format}\t{getattr(c.value, 'text', c.value)}"
            for ws in wb.worksheets for row in ws.iter_rows() for c in row}  # fmt: skip


def test_a_two_decimal_base_leaves_no_whole_amount(
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    won = formats("KRW", tmp_path_factory)
    assert len([at for at, text in won.items() if WHOLE.search(text)]) > 100
    for base in ("USD", "EUR"):
        built = formats(base, tmp_path_factory)
        assert [at for at, text in built.items() if WHOLE.search(text)] == []
        changed = {at for at in won if won[at] != built[at] and WHOLE.search(won[at])}
        assert changed == {at for at in won if WHOLE.search(won[at])}


def test_a_whole_number_base_shows_amounts_as_the_won_does(
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    """Every format but a rate's: in the yen a rate can be below 1 (1 KRW is about
    0.11 JPY) and shows more decimals there (#95, `tests/test_rate_formats.py`)."""
    won, yen = formats("KRW", tmp_path_factory), formats("JPY", tmp_path_factory)
    rates = {at for at, text in yen.items() if "[<1]" in text.split("\t")[0]}
    assert len(rates) > 1000  # the input sheet's rate column and the rest
    assert {at: text.split("\t")[0] for at, text in won.items() if at not in rates} == {
        at: text.split("\t")[0] for at, text in yen.items() if at not in rates
    }
