"""The workbook's Return of capital type (#75, piece C2): offered, worded, and counted as money
in. Its cost columns are tested in `test_return_of_capital_cost.py`. Google Sheets is not run:
the tests read the built workbook's words and formulas."""

from __future__ import annotations

import pytest

from owlfolio.sheet import labels, labels_en
from owlfolio.sheet.context import new_build
from owlfolio.sheet.labels import Sheet, language
from owlfolio.sheet.layout import In, Tx
from owlfolio.sheet.sheets import inputs, trades
from owlfolio.trades import SHEET_KINDS, Kind

ROC = Kind.RETURN_OF_CAPITAL


def test_return_of_capital_follows_transfer_in_the_drop_down() -> None:
    assert SHEET_KINDS[SHEET_KINDS.index(Kind.TRANSFER) + 1] is ROC


@pytest.mark.parametrize(("lang", "name"), [("ko", "자본 반환"), ("en", "Return of capital")])
def test_it_has_a_name_and_a_help_line_in_each_language(lang: str, name: str) -> None:
    with language(lang):
        assert labels.kind_name(ROC) == name
        fields = labels.FIELD_NAMES if lang == "ko" else labels_en.FIELD_NAMES
        assert [f for f, _ in labels.field_help(ROC)] == [
            fields["code"], fields["amount"]]  # fmt: skip


def test_it_needs_a_code_and_an_amount_and_leaves_the_rest_unused() -> None:
    assert ROC in inputs.ROLES[In.CODE][0]
    assert ROC in inputs.ROLES[In.AMOUNT][0]
    assert ROC in inputs.unused(In.QTY)
    assert ROC in inputs.unused(In.FEE)


def test_money_back_is_money_in_the_cash_column() -> None:
    ctx = new_build()
    trades.build(ctx)
    cash = str(ctx[Sheet.TRADES][f"{Tx.CASH}{trades.FIRST}"].value)
    assert f'"{ROC.value}"' in cash.split(f",{trades.c(Tx.NET)},IF(")[0]
