"""A trade whose amount is missing adds nothing to the totals, so they are short (#360): the
sheet's warning counts the input rows whose check says so, right after the rows left out
for their quantity. The row itself still counts, as 0: which rows count does not change."""

from __future__ import annotations

import pytest

from owlfolio.sheet import layout
from owlfolio.sheet.labels import INPUT, Sheet, language, sheet_name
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


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_second_kind_counts_the_rows_marked_amount_needed(builds: Builds, lang: str) -> None:
    """Counted from the input sheet's check column, so a row the check marks for an earlier
    reason (its quantity, its currency) is counted by that reason's kind alone. The values
    themselves are checked in Google Sheets: no test computes a formula."""
    start, end = WORDS[lang]
    wb = builds.read(lang)
    with language(lang):
        lists = wb[sheet_name(Sheet.LISTS)]
        checks, need = layout.TRADE_CHECKS.ref(), INPUT["need_amount"]
    kinds = layout.WARNING_KINDS
    cell = lists[f"{kinds.first_col}{kinds.first_row + 1}"]
    assert cell.value == f'=LET(n,COUNTIF({checks},"{need}"),IF(n>0,"{start}"&n&"{end}",""))'
    # It is joined into what the app reads, after the wrong-quantity kind.
    full = str(lists[layout.WARNING_FULL.a1].value)
    assert full.startswith(f"={kinds.first_col}{kinds.first_row}&{cell.coordinate}&")
