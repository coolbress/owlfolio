"""The base currency a template is built in (#38): the short list, the named value on the
contract sheet, and the reference model run in two bases.

Seams: `money.check_base`, the built workbook saved and read back (its defined name and
the contract sheet's cell), and `reference.calculate`. Reading the name through the
Sheets API from the real template is not done here.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest
from openpyxl import load_workbook

from owlfolio.money import BASES, check_base
from owlfolio.reference import Result, calculate
from owlfolio.sheet.sheets.contract import BASE_NAME, OWN
from owlfolio.sheet.workbook import build_workbook
from owlfolio.trades import Kind, Trade

#: An invented sample whose trades are all in the base: no exchanges, and every row names
#: its currency (written here as "BASE"), so that no code becomes foreign in either base.
#: It stays valid when exchanges are entered by amounts (#47), since it has none.
BASE_ONLY = (
    Trade(date(2026, 1, 2), "a", Kind.DEPOSIT, None, "BASE", None, 10_000_000),
    Trade(date(2026, 1, 5), "a", Kind.BUY, "AAA", "BASE", 10, 50_000, 500),
    Trade(date(2026, 1, 5), "a", Kind.BUY, "BBB", "BASE", 3, 120_000),
    Trade(date(2026, 2, 9), "a", Kind.SELL, "AAA", "BASE", 4, 60_000, 300),
    Trade(date(2026, 3, 3), "a", Kind.DIVIDEND, "BBB", "BASE", None, 9_000, 1_386),
    Trade(date(2026, 3, 31), "a", Kind.INTEREST, None, "BASE", None, 1_200),
    Trade(date(2026, 4, 1), "a", Kind.SPLIT, "BBB", "BASE", 3),
    Trade(date(2026, 5, 6), "a", Kind.SELL, "BBB", "BASE", 2, 70_000, 200),
    Trade(date(2026, 6, 1), "a", Kind.WITHDRAWAL, None, "BASE", None, 2_000_000),
)


def in_base(base: str) -> Result:
    return calculate([replace(t, currency=base) for t in BASE_ONLY], base)


def test_the_bases_are_the_tested_short_list() -> None:
    assert BASES == ("KRW", "USD", "JPY", "EUR")
    assert [check_base(code) for code in BASES] == list(BASES)


@pytest.mark.parametrize("code", ["GBP", "krw", "", "KRW "])
def test_another_base_is_refused_with_the_four_choices(code: str) -> None:
    with pytest.raises(ValueError, match="KRW, USD, JPY, EUR"):
        check_base(code)


def test_a_build_refuses_a_base_off_the_list() -> None:
    with pytest.raises(ValueError, match="KRW, USD, JPY, EUR"):
        build_workbook(lang="ko", base="GBP")


@pytest.mark.parametrize(("lang", "base"), [("ko", "KRW"), ("en", "KRW"), ("ko", "USD"),
                                            ("en", "JPY")])  # fmt: skip
def test_the_contract_sheet_names_the_base(tmp_path: Path, lang: str, base: str) -> None:
    path = tmp_path / "built.xlsx"
    build_workbook(lang=lang, base=base).save(path)
    wb = load_workbook(path)
    sheet, cell = next(iter(wb.defined_names[BASE_NAME].destinations))
    assert wb[sheet][cell.replace("$", "")].value == base
    assert wb[sheet][cell.replace("$", "")[0] + "1"].value == BASE_NAME


def test_the_base_is_one_of_the_contract_sheets_own_cells() -> None:
    assert BASE_NAME == "owl_base_currency"
    assert BASE_NAME in OWN


def test_trades_all_in_the_base_give_the_same_quantities_in_krw_and_usd() -> None:
    krw, usd = in_base("KRW"), in_base("USD")
    assert krw.totals == usd.totals
    assert krw.positions == usd.positions
    assert krw.cash == {"KRW": usd.cash["USD"]}
    assert set(usd.cash) == {"USD"}
    assert all(pool.units == pool.basis_krw == 0 for pool in krw.pools.values())
    assert all(pool.units == pool.basis_krw == 0 for pool in usd.pools.values())


def test_the_base_only_sample_checks_what_it_should() -> None:
    """The sample's own numbers, so that two equal wrong answers cannot pass the test above."""
    out = in_base("USD")
    assert out.totals.net_in == 10_000_000 - 2_000_000
    assert out.totals.income == (9_000 - 1_386) + 1_200
    assert out.totals.tax == 1_386
    assert out.totals.fx_gain == 0
    # AAA: 10 cost 500,500; 4 sold for 239,700 against 4/10 of the cost (200,200).
    # BBB: 3 cost 360,000, split to 6; 2 sold for 139,800 against 2/6 of the cost (120,000).
    assert out.totals.realized == pytest.approx((239_700 - 200_200) + (139_800 - 120_000))
    assert (out.positions["AAA"].quantity, out.positions["BBB"].quantity) == (6, 4)
    assert out.positions["BBB"].cost_krw == pytest.approx(240_000)
    spent = 500_500 + 360_000 - 239_700 - 139_800
    assert out.cash["USD"] == pytest.approx(8_000_000 - spent + 7_614 + 1_200)
