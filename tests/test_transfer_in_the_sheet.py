"""The workbook's Transfer type (#75, piece C3): offered, worded, and what the check column
says of a row. Google Sheets is not run: the tests read the built formulas."""

from __future__ import annotations

from datetime import date

import pytest

from owlfolio.reference import calculate
from owlfolio.sheet.context import new_build
from owlfolio.sheet.labels import FIELD_HELP, INPUT, Sheet, kind_name, language
from owlfolio.sheet.layout import Check, In
from owlfolio.sheet.sheets import inputs
from owlfolio.trades import SHEET_KINDS, Kind, Trade

MOVE = Kind.TRANSFER


@pytest.mark.parametrize(("lang", "name"), [("ko", "옮기기"), ("en", "Transfer")])
def test_transfer_follows_fee_in_the_drop_down_with_help(lang: str, name: str) -> None:
    assert SHEET_KINDS[SHEET_KINDS.index(Kind.FEE) + 1] is MOVE
    with language(lang):
        assert kind_name(MOVE) == name
        assert [field for field, _ in FIELD_HELP[MOVE]] == ["code", "amount"]


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_check_asks_for_what_a_transfer_is_missing_in_order(lang: str) -> None:
    with language(lang):
        ctx = new_build()
        inputs.build(ctx)
        formula = str(ctx[Sheet.INPUT][f"{Check.MESSAGE}{inputs.FIRST - 1}"].value)
        # Both accounts first, then what is moved; the shortfall after the totals' own.
        keys = ("need_account", "need_to", "same_to", "need_qty", "need_amount", "short",
                "moved_short", "at_today", "new_to", "dup_id")  # fmt: skip
        at = [formula.rindex(f'"{INPUT[key]}"') for key in keys]
        # Each fits the check column.
        assert all(len(INPUT[key]) <= 31 for key in keys[:3] + keys[6:9])
    assert at == sorted(at)
    # A sale's own words, where the column marks a sale rather than a transfer.
    with language(lang):
        sold, moved = INPUT["sold_short"], INPUT["moved_short"]
    assert f'IF(kc="{Kind.SELL.value}","{sold}","{moved}")' in formula
    sender, receiver = (f"TRIM({inputs.box(x)})" for x in (In.ACCOUNT, In.TO_ACCOUNT))
    move = f'(kc="{MOVE.value}")'
    assert f'IF({move}*({sender}="")>0,' in formula
    assert f"IF({move}*({receiver}={sender})>0," in formula
    # A quantity or an amount that is no number above zero is asked for again.
    for col in (In.QTY, In.AMOUNT):
        assert f"*(1-ISNUMBER({inputs.box(col)})*({inputs.box(col)}>0))" in formula


@pytest.mark.parametrize(
    "row",
    [
        Trade(date(2026, 1, 6), "", MOVE, amount=100, to_account="ISA"),
        Trade(date(2026, 1, 6), "일반", MOVE, amount=0, to_account="ISA"),
        Trade(date(2026, 1, 6), "일반", MOVE, amount=-100, to_account="ISA"),
        Trade(date(2026, 1, 6), "일반", MOVE, "KRX:005930", None, -1, to_account="ISA"),
    ],
)
def test_the_reference_moves_nothing_without_a_sender_or_something_above_zero(row: Trade) -> None:
    held = Trade(date(2026, 1, 5), "일반", Kind.BUY, "KRX:005930", None, 10, 700_000)
    before, after = calculate([held]).accounts, calculate([held, row]).accounts
    assert after.get("일반") == before.get("일반")
    assert "ISA" not in after
