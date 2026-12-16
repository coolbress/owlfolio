"""The "same period" card compares with one index the person picks (#48, piece 2): a
drop-down on the dashboard, default S&P 500, a ticker typed by hand allowed; the card and
the performance sheet show its change since the first trade day, in the index's own currency.

Seams: the ticker table (`owlfolio.markets`), the built workbook saved and read back (the
choice cell, its validation rule, the lists sheet's cells and formulas), and
`contract.describe()`. The values a formula gives, and whether the drop-down is still there
after the xlsx is converted to Google Sheets, are seen in Google Sheets only.
"""

from __future__ import annotations

import re

import pytest

from owlfolio import markets
from owlfolio.sheet import layout
from owlfolio.sheet.labels import Sheet, language, sheet_name
from owlfolio.sheet.sheets import contract
from shared_builds import Builds

#: The ticket's list, in order (#48): the first is the default.
NAMES = ["S&P 500", "NASDAQ", "Dow", "VT", "KOSPI", "Nikkei 225", "TOPIX", "Euro Stoxx 50",
         "DAX", "CAC 40"]  # fmt: skip


def test_the_list_holds_the_tickets_indexes_and_the_first_is_the_default() -> None:
    assert [name for name, _, _ in markets.BENCHMARKS] == NAMES
    assert markets.BENCHMARKS[0] == ("S&P 500", "INDEXSP:.INX", "USD")
    assert markets.DEFAULT_BENCHMARK == "S&P 500"


def test_every_listed_index_that_the_strip_shows_has_the_strip_s_ticker() -> None:
    shown = {name: tick for base in markets.BASE_INDEXES for name, tick in markets.strip(base)}
    listed = {name: tick for name, tick, _ in markets.BENCHMARKS}
    assert {n: t for n, t in shown.items() if n in listed} == {
        n: listed[n] for n in shown if n in listed
    }


def test_the_list_fits_a_validation_rule_and_no_name_has_a_comma() -> None:
    written = ",".join(name for name, _, _ in markets.BENCHMARKS)
    assert len(written) < 255  # a rule's written list is cut at 255 characters
    assert all("," not in name and "," not in tick for name, tick, _ in markets.BENCHMARKS)
    assert re.fullmatch(r"[A-Z]+:\.?[A-Z0-9]+", markets.BENCHMARKS[0][1])


@pytest.fixture(scope="module", params=["ko", "en"])
def lang(request: pytest.FixtureRequest) -> str:
    return str(request.param)


def test_the_choice_cell_holds_the_default_and_a_list_written_into_its_rule(
    builds: Builds, lang: str
) -> None:
    wb = builds.read(lang)
    with language(lang):
        ws = wb[sheet_name(Sheet.DASHBOARD)]
        cell = layout.BENCH_CHOICE
    assert ws[cell.a1].value == "S&P 500"
    rules = [dv for dv in ws.data_validations.dataValidation if cell.a1 in str(dv.sqref)]
    assert len(rules) == 1
    rule = rules[0]
    assert rule.type == "list"
    assert str(rule.formula1) == '"' + ",".join(NAMES) + '"'  # not another sheet's range
    assert not rule.showErrorMessage  # a ticker typed by hand is kept


def test_the_lists_sheet_holds_the_table_and_the_chosen_index_s_change_and_name(
    builds: Builds, lang: str
) -> None:
    wb = builds.read(lang)
    with language(lang):
        ws = wb[sheet_name(Sheet.LISTS)]
        table, choice = layout.BENCHMARKS, layout.BENCH_CHOICE.ref()
        table_ref = table.ref()
        change, name = layout.BENCH_CHANGE, layout.BENCH_NAME
    rows = [tuple(ws[f"{col}{r}"].value for col in "XYZ")
            for r in range(table.first_row, table.last_row + 1)]  # fmt: skip
    assert rows == list(markets.BENCHMARKS)
    formula = str(ws[change.a1].value)
    assert choice in formula
    assert table_ref in formula  # a name is looked up; what is not on the list is the ticker
    assert str(ws[name.a1].value).startswith("=")
    assert choice in str(ws[name.a1].value)


def test_the_card_and_the_performance_sheet_read_the_chosen_change(
    builds: Builds, lang: str
) -> None:
    wb = builds.read(lang)
    with language(lang):
        dash, perf = wb[sheet_name(Sheet.DASHBOARD)], wb[sheet_name(Sheet.PERFORMANCE)]
        change, name = layout.BENCH_CHANGE.ref(), layout.BENCH_NAME.ref()
        period = layout.BENCH_CHANGE_5Y.ref()  # the benchmark block's, over its period (#498)
    assert str(dash["Q30"].value) == f'=IF({period}="","",{period})'
    assert str(perf["K4"].value) == f"={change}"
    assert name in str(perf["K5"].value)
    assert layout.SP500.a1 not in str(dash["Q30"].value) + str(perf["K4"].value)


def test_the_old_names_stay_and_two_neutral_ones_are_added_at_version_8() -> None:
    described = contract.describe()
    names = described["names"]
    assert isinstance(names, dict)
    assert {"owl_sp500", "owl_kospi"} <= set(names)
    assert {"owl_benchmark_change", "owl_benchmark_name"} <= set(names)
    assert described["version"] == contract.CONTRACT_VERSION == 8
    for key in ("owl_benchmark_change", "owl_benchmark_name"):
        assert names[key]["app"] == "read"
        assert not re.search(r"S&P|KOSPI|NASDAQ", str(names[key]["about"]))
