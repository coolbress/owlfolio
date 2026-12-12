"""A trade whose amount is missing adds nothing to the totals, so they are short (#360): the
sheet's warning counts the input rows whose check says so, right after the rows left out
for their quantity. The row itself still counts, as 0: which rows count does not change."""

from __future__ import annotations

import re
from datetime import date

import pytest

from owlfolio.reference import calculate
from owlfolio.sheet import layout
from owlfolio.sheet.labels import INPUT, Sheet, language, sheet_name
from owlfolio.sheet.layout import Check, In, Tx
from owlfolio.sheet.refs import down
from owlfolio.trades import Kind, Trade
from shared_builds import Builds

#: The decided words (2026-12-11), mirroring the wrong-quantity kind's.
WORDS = {
    "ko": (
        "금액이 없어 합계가 모자란 거래: ",
        "줄. 입력 시트에서 금액 필요 줄의 금액을 적으세요.  ",
    ),
    "en": (
        "Short in the totals, no amount: ",
        " row(s). Fill in the rows marked Amount needed on the input sheet.  ",
    ),
}


#: The types whose Amount is money the totals take in (#372, decided 2026-12-11): not a
#: transfer (counted only when its check asks for the amount), a split (no amount) nor a
#: corporate action (its Amount is shares or a ratio).
MONEY = {"deposit", "withdrawal", "buy", "sell", "dividend", "interest", "fx_buy", "fx_sell",
         "fee", "return_of_capital"}  # fmt: skip


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_second_kind_counts_the_rows_marked_amount_needed(builds: Builds, lang: str) -> None:
    """The rows the check marks for the amount, and the rows the trade calculation flags
    (`Tx.NO_AMOUNT`): no row is both. The values themselves are checked in Google Sheets:
    no test computes a formula."""
    start, end = WORDS[lang]
    wb = builds.read(lang)
    with language(lang):
        lists = wb[sheet_name(Sheet.LISTS)]
        checks, need = layout.TRADE_CHECKS.ref(), INPUT["need_amount"]
        flags = layout.column(Sheet.TRADES, Tx.NO_AMOUNT, layout.TRADE_FIRST_ROW)
    kinds = layout.WARNING_KINDS
    cell = lists[f"{kinds.first_col}{kinds.first_row + 1}"]
    count = f'COUNTIF({checks},"{need}")+SUM({flags})'
    assert cell.value == f'=LET(n,{count},IF(n>0,"{start}"&n&"{end}",""))'
    # It is joined into what the app reads, after the wrong-quantity kind.
    full = str(lists[layout.WARNING_FULL.a1].value)
    assert full.startswith(f"={kinds.first_col}{kinds.first_row}&{cell.coordinate}&")


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_calculation_flags_a_money_row_it_takes_in_with_no_amount(
    builds: Builds, lang: str
) -> None:
    """1 on a row of a money type that the totals take in (the calculation gives it a type)
    whose Amount is blank and whose check shows an earlier message than the amount's: no
    code, a wrong Order number, a value in a cell its type does not use (#372)."""
    wb = builds.read(lang)
    with language(lang):
        flag = str(wb[sheet_name(Sheet.TRADES)][f"{Tx.NO_AMOUNT}{layout.TRADE_FIRST_ROW}"].value)
        need, first = INPUT["need_amount"], layout.TRADE_FIRST_ROW
        amount = layout.column(Sheet.INPUT, In.AMOUNT, first)
        check = layout.column(Sheet.INPUT, Check.MESSAGE, first)
    assert set(re.findall(r'kc="(\w+)"', flag)) == MONEY
    assert f'({down(Tx.KIND, first)}<>"")' in flag  # taken in: the calculation gives it a type
    assert f'({amount}="")' in flag
    assert f'IFERROR({check}<>"{need}",1)' in flag  # never a row the check already counts


def test_a_buy_with_no_code_still_spends_its_money() -> None:
    """Why such a row with no amount is counted (#372, decided 2026-12-11): the calculation
    does not leave out a buy whose code is missing: its money leaves the cash, so a missing
    amount leaves the cash too high."""
    deposit = Trade(date(2026, 1, 1), "", Kind.DEPOSIT, amount=2_000_000)
    buy = Trade(date(2026, 1, 2), "", Kind.BUY, None, None, 10, 600_000, 1_000)
    assert calculate([deposit, buy]).cash["KRW"] == 1_399_000
