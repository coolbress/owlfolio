"""The order of the type list (#75, decided 2026-12-07), and that moving a type in it changes
nothing a person has typed: a row holds the type's word, and the code is looked up by that
word, not by its place."""

from __future__ import annotations

import pytest

from owlfolio.sheet import layout
from owlfolio.sheet.context import new_build
from owlfolio.sheet.labels import Sheet, kind_name, language
from owlfolio.sheet.sheets import lists
from owlfolio.trades import SHEET_KINDS, Kind


def test_fee_transfer_and_return_of_capital_follow_the_first_nine_in_that_order() -> None:
    assert SHEET_KINDS[9:12] == (Kind.FEE, Kind.TRANSFER, Kind.RETURN_OF_CAPITAL)
    assert SHEET_KINDS[8] is Kind.SPLIT


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_a_typed_word_finds_its_own_type_whatever_the_order(lang: str) -> None:
    with language(lang):
        ctx = new_build()
        lists.build(ctx)
        ws, table = ctx[Sheet.LISTS], layout.KIND_ALIASES
        rows = range(table.first_row, table.first_row + table.rows)
        read = {ws[f"{table.first_col}{r}"].value: ws[f"{table.last_col}{r}"].value for r in rows}
        for kind in SHEET_KINDS:
            assert read[kind_name(kind)] == kind.value
        # The lookup is by the word, exact: no formula takes a type by its place.
        assert layout.kind_code("A1") == f'IFERROR(VLOOKUP(TRIM(A1),{table.ref()},2,FALSE),"")'
