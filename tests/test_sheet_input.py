"""The input sheet ("입력"): its stored digest, and no demand for date order.

The digest covers its values, formulas, data validations and conditional
formats; the sample build adds the example trades, names, targets and settings.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from old_build import KINDS, built_digest, stored_digest
from owlfolio.sheet import layout
from owlfolio.sheet.context import new_build
from owlfolio.sheet.labels import Sheet
from owlfolio.sheet.layout import Check, Found, In, Set
from owlfolio.sheet.sheets import inputs


@pytest.mark.parametrize("kind", KINDS)
def test_input_sheet_equals_its_stored_digest(kind: str, tmp_path: Path) -> None:
    built = built_digest(inputs.build, Sheet.INPUT, kind, tmp_path)
    assert built == stored_digest(Sheet.INPUT, kind)


#: Each automatic column beside a typed table, and the last row its formula fills.
AUTOMATIC = [(c, layout.TRADE_LAST_ROW) for c in (Check.NAME, Check.NET_KRW,
                                                   Check.REALIZED_KRW, Check.MESSAGE)] + [
    (c, layout.TICKER_LAST_ROW) for c in (Set.CHECK, Found.CODE, Found.CHECK)
]  # fmt: skip


@pytest.mark.parametrize(("col", "last"), AUTOMATIC)
def test_automatic_columns_are_filled_from_their_heading(col: str, last: int) -> None:
    """Sorting the data rows cannot carry the formula away: it sits in the heading row.

    Seen in Google Sheets (#34): a sort that included an automatic column moved its
    array formula with its row, leaving the column blank above and misaligned below.
    """
    ctx = new_build(sample=True)
    inputs.build(ctx)
    ws = ctx[Sheet.INPUT]
    head = ws[f"{col}{inputs.FIRST - 1}"].value
    assert isinstance(head, str)
    assert head.startswith("=VSTACK("), head
    assert ",ARRAYFORMULA(" in head
    assert [r for r in range(inputs.FIRST, last + 1) if ws[f"{col}{r}"].value is not None] == []


def test_the_heading_formula_shows_the_heading_text() -> None:
    ctx = new_build()
    inputs.build(ctx)
    head = str(ctx[Sheet.INPUT][f"{Check.NET_KRW}{inputs.FIRST - 1}"].value)
    assert head.startswith('=VSTACK("정산금액"&CHAR(10)&"(원)",ARRAYFORMULA(')


def test_a_bare_six_digit_code_is_answered_with_the_form_to_write() -> None:
    """#35: typing 005930, the row's check says to write KRX:005930.

    It comes right after the missing date, before every other message.
    """
    ctx = new_build()
    inputs.build(ctx)
    formula = str(ctx[Sheet.INPUT][f"{Check.MESSAGE}{inputs.FIRST - 1}"].value)
    code = "TRIM($D$5:$D$1004)"
    assert (
        '"날짜 필요",'
        f'IF(REGEXMATCH({code}&"","^[0-9]{{6}}$"),'
        f'"KRX:"&{code}&" 처럼 적기 (코스닥은 KOSDAQ:)",'
        'IF(((kc="buy")'  # the row's type as its code (#36)
    ) in formula


def test_a_date_earlier_than_the_row_above_is_not_flagged() -> None:
    ctx = new_build(sample=False)
    inputs.build(ctx)
    ws = ctx[Sheet.INPUT]
    above = f"${In.DAY}${inputs.FIRST - 1}:"
    assert above not in ws[f"{Check.MESSAGE}{inputs.FIRST - 1}"].value
    for rng in ws.conditional_formatting:
        assert not str(rng.sqref).startswith(f"{In.DAY}{inputs.FIRST + 1}:"), rng.sqref
