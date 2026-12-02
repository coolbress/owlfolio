"""Formulas branch on internal codes, never on a word the sheet shows (#36).

A transaction type typed in a trade row is turned into its code through the
alias table on the lists sheet, which holds every language's word for every
type; the formulas then compare that code. Google Sheets is not run here: the
tests read the built workbook's cells, formulas, validations and conditional
formats.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path

import pytest
from openpyxl import Workbook, load_workbook
from openpyxl.worksheet.datavalidation import DataValidation

from owlfolio.sheet import labels, layout
from owlfolio.sheet.labels import Sheet, sheet_name
from owlfolio.sheet.layout import Check, Hist, In, Tx
from owlfolio.sheet.workbook import build_workbook
from owlfolio.trades import Kind

#: The words a formula must not compare with: every type's name in every
#: language, and the old values of the "track cash" switch.
TYPE_WORDS = sorted({w for words in labels.KIND_ALIASES.values() for w in words})
SWITCH_WORDS = ["예", "아니오"]


@pytest.fixture(scope="module", params=["blank", "sample"])
def workbook(request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory) -> Workbook:
    path = Path(tmp_path_factory.mktemp("wb")) / f"{request.param}.xlsx"
    build_workbook(sample=request.param == "sample").save(path)
    return load_workbook(path)


def formulas(wb: Workbook) -> Iterator[tuple[str, str]]:
    """Every formula: cells, data validations and conditional formats."""
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                if isinstance(c.value, str) and c.value.startswith("="):
                    yield f"{ws.title}!{c.coordinate}", c.value
        for dv in ws.data_validations.dataValidation:
            yield f"{ws.title} validation {dv.sqref}", str(dv.formula1 or "")
        for cf in ws.conditional_formatting:
            for rule in cf.rules:
                for f in rule.formula or []:
                    yield f"{ws.title} format {cf.sqref}", f


#: The rebalance verdict writes "buy" and "sell" as its own words, the same as two
#: type names; it shows them and compares with none (its colour reads the gap).
VERDICTS = {
    f"{sheet_name(Sheet.REBALANCE)}!{layout.RB_VERDICT.first_col}{r}"
    for r in range(layout.RB_VERDICT.first_row, layout.RB_VERDICT.last_row + 1)
}


def test_no_formula_contains_a_type_word_or_a_switch_word(workbook: Workbook) -> None:
    found = [
        (where, word)
        for where, formula in formulas(workbook)
        if where not in VERDICTS
        for word in [*TYPE_WORDS, *SWITCH_WORDS]
        if f'"{word}"' in formula
    ]
    assert found == []


def alias_table(wb: Workbook) -> list[tuple[str, str]]:
    """The lists sheet's alias rows as (word, code), empty rows left out."""
    area = layout.KIND_ALIASES
    ws = wb[sheet_name(area.on)]
    rows = (
        (ws[f"{area.first_col}{r}"].value, ws[f"{area.last_col}{r}"].value)
        for r in range(area.first_row, area.last_row + 1)
    )
    return [(str(w), str(c)) for w, c in rows if w is not None]


def lookup(table: list[tuple[str, str]], typed: str) -> str:
    """What the sheet's `VLOOKUP(TRIM(typed),table,2,FALSE)` finds: the first row whose
    word equals the trimmed text, ignoring case, as Google Sheets compares; "" for none."""
    key = " ".join(typed.split()).casefold()
    return next((code for word, code in table if word.casefold() == key), "")


@pytest.mark.parametrize(
    ("typed", "code"),
    [("매수", "buy"), ("Buy", "buy"), ("  매도 ", "sell"), ("SELL CURRENCY", "fx_sell"),
     ("환전(원→외화)", "fx_buy"), ("Split", "split"), ("사다", ""), ("", "")],
)  # fmt: skip
def test_a_type_typed_in_either_language_finds_its_code(
    workbook: Workbook, typed: str, code: str
) -> None:
    """When "매수" is typed as a trade's type in an English sheet, the trade is a buy."""
    assert lookup(alias_table(workbook), typed) == code


def test_the_alias_table_holds_every_word_once_names_first(workbook: Workbook) -> None:
    table = alias_table(workbook)
    words = [w.casefold() for w, _ in table]
    assert len(words) == len(set(words))
    assert {(w, k.value) for k, ws in labels.KIND_ALIASES.items() for w in ws} == set(table)
    assert table[: len(Kind)] == [(labels.kind_name(k), k.value) for k in Kind]


def test_the_type_column_is_the_code_looked_up_in_the_alias_table(workbook: Workbook) -> None:
    head = workbook[sheet_name(Sheet.TRADES)][f"{Tx.KIND}{layout.TRADE_FIRST_ROW}"].value
    typed = layout.column(Sheet.INPUT, In.KIND, layout.TRADE_FIRST_ROW)
    assert f"VLOOKUP(TRIM({typed}),{layout.KIND_ALIASES.ref()},2,FALSE)" in str(head)


def type_validation(wb: Workbook) -> DataValidation:
    ws = wb[sheet_name(Sheet.INPUT)]
    first = f"{In.KIND}{layout.TRADE_FIRST_ROW}"
    found: DataValidation = next(
        dv for dv in ws.data_validations.dataValidation if first in dv.sqref
    )
    return found


def test_the_type_drop_down_offers_this_language_and_warns(workbook: Workbook) -> None:
    """Another language's word is kept, with a warning, so it can be calculated."""
    dv = type_validation(workbook)
    assert dv.formula1 == "=" + layout.KIND_LIST.ref()
    assert layout.KIND_LIST.rows == len(Kind)
    assert (dv.showErrorMessage, dv.errorStyle) == (True, "warning")
    assert dv.error == labels.INPUT["kind_warning"]


def test_a_word_no_language_has_is_named_in_the_check_column(workbook: Workbook) -> None:
    ws = workbook[sheet_name(Sheet.INPUT)]
    message = str(ws[f"{Check.MESSAGE}{layout.TRADE_FIRST_ROW - 1}"].value)
    kind = f"${In.KIND}${layout.TRADE_FIRST_ROW}:${In.KIND}${layout.TRADE_LAST_ROW}"
    code = f'IFERROR(VLOOKUP(TRIM({kind}),{layout.KIND_ALIASES.ref()},2,FALSE),"")'
    assert f"LET(kc,{code}," in message
    assert f'IF(kc="","{labels.INPUT["unknown_kind"]}",' in message


def test_the_type_hints_read_the_code_through_indirect(workbook: Workbook) -> None:
    ws = workbook[sheet_name(Sheet.INPUT)]
    rules = [f for cf in ws.conditional_formatting for r in cf.rules for f in r.formula or []]
    on_type = [f for f in rules if f"${In.KIND}{layout.TRADE_FIRST_ROW}" in f]
    assert on_type
    alias = f'INDIRECT("{layout.KIND_ALIASES.ref()}")'
    codes = [f for f in on_type if re.search(r'="[a-z_]+"', f)]
    assert codes
    assert [f for f in codes if alias not in f] == []


def test_the_history_shows_each_code_as_this_languages_name(workbook: Workbook) -> None:
    """The first alias row for a code is this language's name (checked above)."""
    ws = workbook[sheet_name(Sheet.HISTORY)]
    listed = str(ws[f"{Hist.DAY}{layout.HISTORY_FIRST_ROW}"].value)
    area = layout.KIND_ALIASES
    words, codes = (layout.column_area(area, c) for c in (area.first_col, area.last_col))
    assert f"XLOOKUP(kinds,{codes},{words},kinds)" in listed


def test_no_formula_compares_with_an_asset_class_word(workbook: Workbook) -> None:
    """The class guess may write a class's name; nothing compares with one."""
    compared = [
        (where, word)
        for where, formula in formulas(workbook)
        for word in labels.ASSET_CLASSES
        if re.search(rf'(=|<>)"{re.escape(word)}"|"{re.escape(word)}"(=|<>)', formula)
    ]
    assert compared == []
