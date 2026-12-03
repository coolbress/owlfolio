"""The calculation formulas read the base currency instead of naming the won (#38, part 2).

Seams: the built workbook saved and read back, its formulas read as text, and the lint.
What the formulas compute is checked by the check sheet in Google Sheets, against the
reference model run in the same base (`tests/test_base_currency.py`); that is not done here.
"""

from __future__ import annotations

from dataclasses import dataclass

import pytest
from openpyxl import Workbook, load_workbook
from openpyxl.worksheet.worksheet import Worksheet

from owlfolio.sheet import layout
from owlfolio.sheet.labels import Sheet, currencies, language, sheet_name
from owlfolio.sheet.lint import lint
from owlfolio.sheet.sheets.contract import BASE_NAME, places
from owlfolio.sheet.workbook import build_workbook


@dataclass
class Built:
    wb: Workbook
    lang: str
    base: str

    def __getitem__(self, which: Sheet) -> Worksheet:
        with language(self.lang):
            return self.wb[sheet_name(which)]

    def formulas(self, which: Sheet) -> dict[str, str]:
        texts = {c.coordinate: str(getattr(c.value, "text", c.value) or "")
                 for row in self[which].iter_rows() for c in row}  # fmt: skip
        return {at: text for at, text in texts.items() if text.startswith("=")}

    def base_cell(self) -> str:
        with language(self.lang):
            return layout.BASE.ref()


@pytest.fixture(scope="module", params=[("ko", "KRW"), ("en", "USD"), ("ko", "JPY")],
                ids=lambda b: "-".join(b))  # fmt: skip
def built(request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory) -> Built:
    lang, base = request.param
    path = tmp_path_factory.mktemp("built") / f"{lang}-{base}.xlsx"
    build_workbook(lang=lang, base=base).save(path)
    return Built(load_workbook(path), lang, base)


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_layout_names_the_contract_sheets_base_cell(lang: str) -> None:
    with language(lang):
        at = places()[BASE_NAME]
        assert (at.first_col, at.first_row) == (layout.BASE.col, layout.BASE.row)
        assert layout.BASE.ref() == f"'{sheet_name(Sheet.CONTRACT)}'!$C$2"


def test_the_base_cell_holds_the_build_s_base(built: Built) -> None:
    assert built[Sheet.CONTRACT][layout.BASE.a1].value == built.base


@pytest.mark.parametrize("which", [Sheet.TRADES, Sheet.CURRENCIES])
def test_the_trade_and_currency_calculations_never_name_the_won(built: Built, which: Sheet) -> None:
    assert {at: f for at, f in built.formulas(which).items() if '"KRW"' in f} == {}


def test_the_base_is_read_from_the_contract_sheet(built: Built) -> None:
    base, first = built.base_cell(), layout.CURRENCY_FIRST_ROW
    trades, curs = built.formulas(Sheet.TRADES), built.formulas(Sheet.CURRENCIES)
    assert f"<>{base})>0)" in trades[f"{layout.Tx.FX_ADD}{layout.TRADE_FIRST_ROW}"]
    assert curs[f"A{first}"].startswith(f"=UNIQUE(VSTACK({base},")
    live = curs[f"{layout.CURRENCY_LIVE}{first}"]
    assert f'GOOGLEFINANCE("CURRENCY:"&$A{first}&{base})' in live
    assert f"$A{first}={base}" in live  # the base's own rate is not fetched
    assert f"IF($A{first}={base},1," in curs[f"{layout.Cur.RATE}{first}"]


def test_the_currency_lists_start_with_the_base(built: Built) -> None:
    listed = currencies(built.base)
    assert listed[0] == built.base
    assert sorted(listed) == sorted(currencies("KRW"))
    area, lists = layout.CURRENCY_LIST, built[Sheet.LISTS]
    rows = range(area.first_row, area.last_row + 1)
    assert tuple(lists[f"{area.first_col}{r}"].value for r in rows) == listed
    entry = built[Sheet.INPUT]
    offered = [str(dv.formula1) for dv in entry.data_validations.dataValidation]
    assert f'"{",".join(listed)}"' in offered
    manual = layout.MANUAL_FX
    labels = [entry[f"{manual.first_col}{r}"].value
              for r in range(manual.first_row, manual.last_row + 1)]  # fmt: skip
    assert [str(label).split(" ")[0] for label in labels] == list(listed[1:])


def test_a_build_in_each_base_passes_the_lint(built: Built) -> None:
    assert [str(p) for p in lint(built.wb)] == []
