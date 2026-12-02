"""The whole English workbook (#36): its stored digests, the lint over its formulas and
sheet names, and no formula comparing a word it shows. The Korean build's counterparts
are in test_workbook.py and test_kind_codes.py."""

from __future__ import annotations

import re

import pytest
from openpyxl import Workbook

import english_digests
from owlfolio.sheet import labels, labels_en, layout
from owlfolio.sheet.labels import Sheet
from owlfolio.sheet.lint import lint
from test_kind_codes import (
    SWITCH_WORDS,
    TYPE_WORDS,
    VERDICT_WORDS,
    alias_table,
    formulas,
    lookup,
)


@pytest.fixture(scope="module", params=english_digests.KINDS)
def built(
    request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory
) -> tuple[str, Workbook]:
    kind = str(request.param)
    return kind, english_digests.built(kind, tmp_path_factory.mktemp(f"english-{kind}"))


def test_the_sheet_names_order_and_visibility_are_the_stored_ones(
    built: tuple[str, Workbook],
) -> None:
    kind, wb = built
    assert english_digests.record(wb)["sheets"] == english_digests.stored()[kind]["sheets"]


def test_every_english_sheet_equals_its_stored_digest(built: tuple[str, Workbook]) -> None:
    kind, wb = built
    now, then = english_digests.record(wb)["digests"], english_digests.stored()[kind]["digests"]
    assert isinstance(now, dict)
    assert isinstance(then, dict)
    assert [name for name in now if now[name] != then.get(name)] == []


def test_the_lint_finds_nothing_in_an_english_build(built: tuple[str, Workbook]) -> None:
    """The lint reads English sheet names, which hold spaces (`'Trade calc'!`)."""
    _, wb = built
    assert [str(p) for p in lint(wb)] == []


def test_no_english_sheet_name_holds_a_comma_or_a_parenthesis() -> None:
    """The lint splits a call's arguments on commas and counts parentheses without
    reading quotes, so a sheet name holding either would be read wrong."""
    assert [name for name in labels_en.SHEET_NAMES.values() if re.search(r"[,()]", name)] == []


def test_the_one_sheet_rule_reads_a_sheet_name_with_spaces() -> None:
    """A range whose INDEX half names another spaced sheet is caught; the same range on
    one sheet passes."""
    wb = Workbook()
    first = wb.active
    assert first is not None
    first.title = "Trade calc"
    wb.create_sheet("Rates and lists")
    one = "'Trade calc'!$A$5:INDEX('Trade calc'!$A:$A,ROWS('Trade calc'!$A:$A))"
    first["A1"] = f"=SUM({one})"
    first["A2"] = "=SUM('Trade calc'!$A$5:INDEX('Rates and lists'!$A:$A,ROWS('Trade calc'!$A:$A)))"
    assert [(p.rule, p.cell) for p in lint(wb)] == [("one-sheet", "A2")]


#: The rebalance verdict writes "Buy" and "Sell", the same as two type names; it shows
#: them and compares with none (its colour reads the gap).
VERDICTS = {
    f"{labels_en.SHEET_NAMES[Sheet.REBALANCE]}!{layout.RB_VERDICT.first_col}{r}"
    for r in range(layout.RB_VERDICT.first_row, layout.RB_VERDICT.last_row + 1)
}
CLASS_WORDS = [*labels.ASSET_CLASSES.values(), *labels_en.ASSET_CLASSES.values()]
#: A word on either side of `=` or `<>`.
COMPARED = '(=|<>)"{w}"|"{w}"(=|<>)'


def test_no_english_formula_compares_a_type_switch_or_class_word(
    built: tuple[str, Workbook],
) -> None:
    """Types, the yes/no switch and asset classes are compared as codes in an English
    build too, whatever language the words are in. Google Sheets compares text without
    case, but a type's code is its English name in small letters (`buy`), so type words
    are matched as written; class words, which no formula compares as code or as word,
    are matched in any case."""
    _, wb = built
    found = [(where, word) for where, formula in formulas(wb) if where not in VERDICTS
             for word in [*TYPE_WORDS, *SWITCH_WORDS, *VERDICT_WORDS]
             if f'"{word}"' in formula]  # fmt: skip
    found += [(where, word) for where, formula in formulas(wb) for word in CLASS_WORDS
              if re.search(COMPARED.format(w=re.escape(word)), formula, re.IGNORECASE)]  # fmt: skip
    assert found == []


@pytest.mark.parametrize(
    ("typed", "code"),
    [("Buy", "buy"), ("  sell ", "sell"), ("SELL CURRENCY", "fx_sell"), ("Split", "split"),
     ("매수", ""), ("환전(원→외화)", ""), ("Purchase", "")],
)  # fmt: skip
def test_an_english_build_finds_english_types_and_no_korean_one(
    built: tuple[str, Workbook], typed: str, code: str
) -> None:
    """A Korean type word typed in an English sheet is an unknown type, which the check
    column names (#36, revised 2026-12-03)."""
    _, wb = built
    assert lookup(alias_table(wb, labels_en.SHEET_NAMES[Sheet.LISTS]), typed) == code
