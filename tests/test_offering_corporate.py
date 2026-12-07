"""Offering a merger, a spin-off and a demerger, and the Currency cell without a list (#75).
Google Sheets is not run: the tests read the built cells."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from openpyxl.worksheet.worksheet import Worksheet

from owlfolio.sheet import labels, layout
from owlfolio.sheet.labels import INPUT, Sheet, language, sheet_name
from owlfolio.sheet.layout import Check, Cur, In
from owlfolio.sheet.sheets import inputs
from owlfolio.trades import SHEET_KINDS, Kind
from shared_builds import Builds

CORPORATE = (Kind.MERGER, Kind.SPIN_OFF, Kind.DEMERGER)
NAMES = {"ko": ("합병·종목 변경", "스핀오프", "인적분할"), "en": ("Merger", "Spin-off", "Demerger")}
AMOUNTS = {
    "ko": ("내준 옛 주식 수", "옮길 원가 비율 (20.26%)", "분할 비율 (0.088)"),
    "en": ("old shares given", "cost share to move (20.26%)", "demerger ratio (0.088)"),
}


@pytest.fixture(params=["ko", "en"])
def sheet(request: pytest.FixtureRequest, builds: Builds) -> Iterator[tuple[str, Worksheet]]:
    with language(request.param):
        yield request.param, builds.book(request.param)[sheet_name(Sheet.INPUT)]


def test_the_three_are_offered_at_the_end_with_their_lines(sheet: tuple[str, Worksheet]) -> None:
    lang, _ = sheet
    assert SHEET_KINDS[-3:] == CORPORATE
    assert tuple(map(labels.kind_name, CORPORATE)) == NAMES[lang]
    old = {"ko": "통화: 옛 종목 · 금액: ", "en": "Currency: old stock · Amount: "}[lang]
    assert tuple(map(labels.guide_line, CORPORATE)) == tuple(old + x for x in AMOUNTS[lang])


def test_a_corporate_action_needs_its_four_cells() -> None:
    for col in (In.CODE, In.CUR, In.QTY, In.AMOUNT):
        assert set(CORPORATE) <= set(inputs.ROLES[col][0])
    for col in (In.FEE, In.TO_ACCOUNT):
        assert set(CORPORATE) <= set(inputs.unused(col))


def test_the_currency_cell_has_no_list_and_is_17_wide(sheet: tuple[str, Worksheet]) -> None:
    ws = sheet[1]
    cell = f"{In.CUR}{inputs.FIRST}"
    assert [dv for dv in ws.data_validations.dataValidation if cell in dv.sqref] == []
    assert ws.column_dimensions[In.CUR].width == 17


@pytest.mark.parametrize("base", ["KRW", "USD"])
def test_an_amount_shows_its_decimals_so_a_ratio_reads_as_typed(base: str, builds: Builds) -> None:
    # Two places always, as money; up to eight when typed (a ratio of 0.2026 or 0.088).
    # No condition: Google Sheets cannot give one row's cell its own number format.
    with language("ko"):
        ws = builds.book("ko", base=base)[sheet_name(Sheet.INPUT)]
    for row in (inputs.FIRST, layout.TRADE_LAST_ROW):
        assert ws[f"{In.AMOUNT}{row}"].number_format == '#,##0.00######;-#,##0.00######;"-"'
        assert ws[f"{In.FEE}{row}"].number_format == '#,##0.00;-#,##0.00;"-"'


def test_a_currency_with_no_rate_is_red_before_any_grey_note(
    sheet: tuple[str, Worksheet],
) -> None:
    ws = sheet[1]
    formula = str(ws[f"{Check.MESSAGE}{inputs.FIRST - 1}"].value)
    words = INPUT["unrated"]
    assert len(words) <= 31
    # The value the calculation reads: an exchange's money trimmed, any other as typed.
    rates = layout.column(Sheet.CURRENCIES, Cur.CODE, layout.CURRENCY_FIRST_ROW, Cur.RATE)
    typed = inputs.box(In.CUR)
    fx = '((kc="fx_buy")+(kc="fx_sell")>0)'
    corporate = '((kc="merger")+(kc="spin_off")+(kc="demerger")>0)'
    read = f"IF({fx}>0,UPPER(TRIM({typed})),{typed})"
    rate = f"IFERROR(VLOOKUP({read},{rates},{layout.nth(Cur.CODE, Cur.RATE)},FALSE),0)"
    assert f'IF(({typed}<>"")*(1-{corporate})*({rate}=0)>0,"{words}",' in formula
    assert formula.rindex(f'"{words}"') < formula.rindex(f'"{INPUT["converted_end"]}"')
    greys = [r.formula[0] for e in ws.conditional_formatting for r in e.rules if r.formula]
    assert not any(words in rule for rule in greys)
