"""Formulas branch on internal codes, never on a word the sheet shows (#36): a typed
type becomes its code through the lists sheet's alias table. Google Sheets is not run:
the tests read the built workbook's cells, formulas, validations and formats."""

from __future__ import annotations

import re
from collections.abc import Iterator

import pytest
from openpyxl import Workbook

from owlfolio.sheet import labels, labels_en, layout
from owlfolio.sheet.labels import Sheet, sheet_name
from owlfolio.sheet.layout import Check, Hist, In, Tx
from owlfolio.sheet.sheets import lists
from owlfolio.trades import Kind
from shared_builds import Builds

#: The words a formula must not compare with: every type's name and old name in each
#: language, and the old values of the "track cash" switch.
TYPE_WORDS = sorted({*labels.KIND_NAMES.values(), *labels_en.KIND_NAMES.values(),
                     *(w for t in (labels.KIND_OLD_NAMES, labels_en.KIND_OLD_NAMES)
                       for ws in t.values() for w in ws)})  # fmt: skip
SWITCH_WORDS = ["예", "아니오"]
#: The dashboard's verdict words in each language: the cells hold codes 1 to 3.
VERDICT_WORDS = [
    t[k] for t in (labels.DASHBOARD, labels_en.DASHBOARD) for k in ("warn", "note", "good")
]


@pytest.fixture(scope="module", params=["blank", "sample"])
def workbook(request: pytest.FixtureRequest, builds: Builds) -> Workbook:
    return builds.read("ko", sample=request.param == "sample")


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
        for word in [*TYPE_WORDS, *SWITCH_WORDS, *VERDICT_WORDS]
        if f'"{word}"' in formula
    ]
    assert found == []


def alias_table(wb: Workbook, lists_sheet: str | None = None) -> list[tuple[str, str]]:
    """The lists sheet's alias rows as (word, code), empty rows left out; the sheet is
    found by its Korean name unless another is given."""
    a = layout.KIND_ALIASES
    rows = wb[lists_sheet or sheet_name(a.on)][
        f"{a.first_col}{a.first_row}:{a.last_col}{a.last_row}"
    ]
    return [(str(w.value), str(c.value)) for w, c in rows if w.value is not None]


def lookup(table: list[tuple[str, str]], typed: str) -> str:
    """What the sheet's `VLOOKUP(TRIM(typed),table,2,FALSE)` finds: the first row whose
    word equals the trimmed text, ignoring case, as Google Sheets compares; "" for none."""
    key = " ".join(typed.split()).casefold()
    return next((code for word, code in table if word.casefold() == key), "")


@pytest.mark.parametrize(
    ("typed", "code"),
    [("매수", "buy"), ("  매도 ", "sell"), ("외화 사기", "fx_buy"), ("분할", "split"),
     ("Buy", ""), ("SELL CURRENCY", ""), ("사다", ""), ("", ""),
     ("환전(원→외화)", "")],  # the old name: a row typed under it is in the old form (#47)
)  # fmt: skip
def test_a_type_typed_in_this_language_finds_its_code_and_another_none(
    workbook: Workbook, typed: str, code: str
) -> None:
    """A Korean build holds Korean alone (#36, revised 2026-12-03): "Buy" typed in it is
    an unknown type, which the check column names."""
    assert lookup(alias_table(workbook), typed) == code


def test_the_alias_table_holds_every_word_once_names_first(workbook: Workbook) -> None:
    table = alias_table(workbook)
    words = [w.casefold() for w, _ in table]
    assert len(words) == len(set(words))
    assert {(w, k.value) for k in Kind for w in labels.kind_words(k)} == set(table)
    assert table[: len(Kind)] == [(labels.kind_name(k), k.value) for k in Kind]


def test_more_words_than_the_alias_table_holds_stop_the_build(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A word left out would leave a typed type with no code, so the build stops."""
    room = layout.KIND_ALIASES.rows

    def too_many(kind: Kind) -> tuple[str, ...]:
        return tuple(f"{kind.value} {i}" for i in range(room))

    monkeypatch.setattr(lists, "kind_words", too_many)
    with pytest.raises(ValueError, match=f"do not fit the alias table's {room} rows"):
        lists.alias_rows()


def test_the_type_column_is_the_code_looked_up_in_the_alias_table(workbook: Workbook) -> None:
    head = workbook[sheet_name(Sheet.TRADES)][f"{Tx.KIND}{layout.TRADE_FIRST_ROW}"].value
    typed = layout.column(Sheet.INPUT, In.KIND, layout.TRADE_FIRST_ROW)
    assert f"VLOOKUP(TRIM({typed}),{layout.KIND_ALIASES.ref()},2,FALSE)" in str(head)


def test_the_type_drop_down_offers_this_language_and_warns(workbook: Workbook) -> None:
    """A word not on the list is kept, with a warning; the check column names it."""
    first = f"{In.KIND}{layout.TRADE_FIRST_ROW}"
    rules = workbook[sheet_name(Sheet.INPUT)].data_validations.dataValidation
    dv = next(dv for dv in rules if first in dv.sqref)
    assert dv.formula1 == '"입금,출금,매수,매도,배당,이자,외화 사기,외화 팔기,분할"'
    assert (dv.showErrorMessage, dv.errorStyle) == (True, "warning")
    assert dv.error == labels.INPUT["kind_warning"]
    # Any currency may be written (#38): the list suggests, another code is kept.
    cur = next(dv for dv in rules if f"{In.CUR}{layout.TRADE_FIRST_ROW}" in dv.sqref)
    assert (cur.errorStyle, cur.error) == ("warning", labels.INPUT["currency_warning"])


def test_no_drop_down_reads_another_sheet(workbook: Workbook) -> None:
    """Google Sheets drops, on import, a list validation whose source is another sheet's
    range (seen on the type and currency drop-downs), so every list is written in."""
    rules = [dv for ws in workbook.worksheets for dv in ws.data_validations.dataValidation]
    assert [dv.formula1 for dv in rules if dv.type == "list" and "!" in str(dv.formula1)] == []


def test_a_word_no_language_has_is_named_in_the_check_column(workbook: Workbook) -> None:
    ws = workbook[sheet_name(Sheet.INPUT)]
    message = str(ws[f"{Check.MESSAGE}{layout.TRADE_FIRST_ROW - 1}"].value)
    kind = f"${In.KIND}$5:INDEX(${In.KIND}:${In.KIND},ROWS(${In.KIND}:${In.KIND}))"  # to the end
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
    assert f"IFNA(XLOOKUP(kinds,{codes},{words}),kinds)" in listed


def test_no_formula_compares_with_an_asset_class_word(workbook: Workbook) -> None:
    """The class guess may write a class's name; nothing compares with one."""
    compared = [
        (where, word)
        for where, formula in formulas(workbook)
        for word in [*labels.ASSET_CLASSES.values(), *labels_en.ASSET_CLASSES.values()]
        if re.search(rf'(=|<>)"{re.escape(word)}"|"{re.escape(word)}"(=|<>)', formula)
    ]
    assert compared == []
