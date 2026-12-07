"""The workbook's Fee type (#75, piece C1): offered, worded, calculated as money out that is a
cost, and kept in the reference's day order. Google Sheets is not run: the tests read the
built workbook's words, formulas and tables."""

from __future__ import annotations

import re
from datetime import date

import pytest

from owlfolio.reference import CASH_ORDER, SHARES_PLACE, calculate, order_key
from owlfolio.sheet import labels, labels_en
from owlfolio.sheet.context import new_build
from owlfolio.sheet.labels import Sheet, language
from owlfolio.sheet.layout import In, Tx
from owlfolio.sheet.sheets import inputs, trades
from owlfolio.trades import SHEET_KINDS, Kind, Trade

FEE = Kind.FEE.value


def test_fee_follows_split_in_the_drop_down() -> None:
    assert SHEET_KINDS[SHEET_KINDS.index(Kind.SPLIT) + 1] is Kind.FEE


@pytest.mark.parametrize(("lang", "name"), [("ko", "수수료"), ("en", "Fee")])
def test_fee_has_a_name_and_a_help_line_in_each_language(lang: str, name: str) -> None:
    with language(lang):
        assert labels.kind_name(Kind.FEE) == name
        fields = labels.FIELD_NAMES if lang == "ko" else labels_en.FIELD_NAMES
        assert [f for f, _ in labels.field_help(Kind.FEE)] == [fields["amount"], fields["currency"]]


def test_a_stock_dividend_and_a_bonus_issue_are_read_as_a_split() -> None:
    assert labels.kind_words(Kind.SPLIT) == ("분할", "주식배당", "무상증자")
    assert labels_en.KIND_OLD_NAMES[Kind.SPLIT] == ("Stock dividend", "Bonus issue")
    with language("en"):
        assert labels.kind_words(Kind.SPLIT) == ("Split", "Stock dividend", "Bonus issue")


def _column(col: str) -> str:
    ctx = new_build()
    trades.build(ctx)
    return str(ctx[Sheet.TRADES][f"{col}{trades.FIRST}"].value)


def test_a_fee_is_money_out_in_the_cash_column() -> None:
    """The formula is IF(no type,, IF(money in, net, IF(money out, -net, 0))): a fee is in
    the money-out test, and not in the money-in one."""
    money_in, money_out = _column(Tx.CASH).split(f",{trades.c(Tx.NET)},IF(")
    assert f'"{FEE}"' not in money_in
    assert f'"{FEE}"' in money_out.split(f",-{trades.c(Tx.NET)},0)")[0]


def test_a_fee_takes_the_place_of_a_withdrawal_in_the_cash_key() -> None:
    key = _column(Tx.ORDER)
    place = {m[1]: m[0] for m in re.findall(r'(\d+)\*\(kc="(\w+)"\)', key)}
    assert place[FEE] == place[Kind.WITHDRAWAL.value]


def test_the_reference_gives_a_fee_the_place_of_a_withdrawal_too() -> None:
    assert SHARES_PLACE[Kind.FEE] is Kind.WITHDRAWAL
    assert Kind.FEE not in CASH_ORDER
    day = date(2026, 1, 5)
    fee = Trade(day, "A", Kind.FEE, amount=1)
    withdrawal = Trade(day, "A", Kind.WITHDRAWAL, amount=1)
    assert order_key(fee, 0, CASH_ORDER) == order_key(withdrawal, 0, CASH_ORDER)


def test_money_without_cash_tracking_that_pays_a_fee_is_money_put_in() -> None:
    """With cash not tracked, buys stand in for money put in; a fee is one more such cost."""
    flow = _column(Tx.FLOW)
    assert flow.count(f'"{FEE}"') == 1
    assert flow.index(f'"{Kind.WITHDRAWAL.value}"') < flow.index(f'"{FEE}"')
    assert flow.index(f'"{FEE}"') < flow.index(f'"{Kind.SELL.value}"')


def test_the_totals_say_what_a_fee_does() -> None:
    plain = calculate([Trade(date(2026, 1, 1), "A", Kind.DEPOSIT, amount=100)])
    paid = calculate([Trade(date(2026, 1, 1), "A", Kind.DEPOSIT, amount=100),
                      Trade(date(2026, 1, 2), "A", Kind.FEE, amount=3)])  # fmt: skip
    assert paid.cash["KRW"] == plain.cash["KRW"] - 3
    assert paid.totals.net_in == plain.totals.net_in
    assert paid.totals.fees == 3


def test_the_fee_cell_of_a_fee_row_is_one_to_leave_empty() -> None:
    assert Kind.FEE in inputs.unused(In.FEE)
    assert Kind.FEE not in inputs.unused(In.AMOUNT)
    assert Kind.FEE in inputs.unused(In.CODE)
