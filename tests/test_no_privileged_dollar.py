"""The dollar is no longer a second base: its column, total, rate and lines are gone, and
the largest foreign currency held takes its place where one currency is followed (#38).

Seams: the built workbook saved and read back (cells, number formats, defined names) and
`contract.describe()`. Which currency is largest, and the values shown, are computed in
Google Sheets only; they are not checked here.
"""

from __future__ import annotations

from dataclasses import dataclass

import pytest
from openpyxl import Workbook, load_workbook
from openpyxl.worksheet.worksheet import Worksheet

from owlfolio.sheet import layout
from owlfolio.sheet.labels import Sheet, language, sheet_name
from owlfolio.sheet.sheets import contract
from owlfolio.sheet.workbook import build_workbook

GONE_NAMES = ("owl_usdkrw", "owl_total_usd")


@dataclass
class Built:
    wb: Workbook
    lang: str

    def __getitem__(self, which: Sheet) -> Worksheet:
        with language(self.lang):
            return self.wb[sheet_name(which)]

    def ref(self, cell: layout.Cell) -> str:
        with language(self.lang):
            return cell.ref()


@pytest.fixture(scope="module", params=["ko", "en"])
def built(request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory) -> Built:
    path = tmp_path_factory.mktemp("built") / f"{request.param}.xlsx"
    build_workbook(lang=request.param, sample=True).save(path)
    return Built(load_workbook(path), request.param)


def test_no_cell_asks_for_the_dollars_rate_or_shows_a_dollar_sign(built: Built) -> None:
    cells = [c for ws in built.wb.worksheets for row in ws.iter_rows() for c in row]
    texts = [f"{getattr(c.value, 'text', c.value)}\t{c.number_format}" for c in cells]
    assert [t for t in texts if "USDKRW" in t or "$#,##0" in t or '"$"' in t] == []


def test_the_dollar_cells_are_empty(built: Built) -> None:
    gone = [(Sheet.LISTS, "A25"), (Sheet.LISTS, "B25"), (Sheet.CURRENCIES, "G3"),
            (Sheet.CURRENCIES, "G5"), (Sheet.HOLDINGS, "T5")]  # fmt: skip
    assert [at for which, at in gone if built[which][at].value is not None] == []


def test_the_market_strip_has_three_markets_and_no_rate(built: Built) -> None:
    strip = built[Sheet.DASHBOARD]
    assert [strip[f"{c}3"].value for c in "BEH"] == ["KOSPI", "S&P 500", "NASDAQ"]
    assert strip["K3"].value is None


def test_the_largest_foreign_currency_is_found_by_its_value_in_the_base(built: Built) -> None:
    top = str(built[Sheet.CURRENCIES][layout.TOP_FOREIGN.a1].value)
    base = built.ref(layout.BASE)
    assert top.startswith("=IFERROR(INDEX(SORT(FILTER(")
    assert f"<>{base}" in top
    assert top.endswith(',FALSE),1),"")')


def test_the_rate_line_and_cards_follow_the_largest_foreign_currency(built: Built) -> None:
    fx = built.ref(layout.TOP_FOREIGN)
    line = str(built[Sheet.DASHBOARD][f"D{layout.SIGNALS.first_row + 3}"].value)
    verdict = str(built[Sheet.DASHBOARD][f"C{layout.SIGNALS.first_row + 3}"].value)
    cards = built[Sheet.CURRENCY_VIEW]
    for formula in (line, verdict, cards["I3"].value, cards["I4"].value, cards["K3"].value,
                    cards["K4"].value):  # fmt: skip
        assert fx in str(formula)
        assert '"USD"' not in str(formula)
    assert built.ref(layout.BASE) in str(cards["C4"].value)


def test_the_cards_name_the_base_where_they_named_dollars(built: Built) -> None:
    base = built.ref(layout.BASE)
    for which, cell in ((Sheet.DASHBOARD, "B8"), (Sheet.HOLDINGS_VIEW, "C5"),
                        (Sheet.PERFORMANCE, "C5")):  # fmt: skip
        assert str(built[which][cell].value).endswith(f"&{base}")


def test_the_contract_is_version_two_without_the_dollars_names(built: Built) -> None:
    described = contract.describe()
    assert described["version"] == contract.CONTRACT_VERSION == 2
    names = described["names"]
    assert isinstance(names, dict)
    assert not set(GONE_NAMES) & set(names)
    assert not set(GONE_NAMES) & set(built.wb.defined_names)
    assert all("won" not in str(entry["about"]) for entry in names.values())
