"""The dividends sheet ("배당") equals the old builder's, blank and sample."""

from __future__ import annotations

from pathlib import Path

import pytest

from old_build import KINDS, built_digest, stored_digest
from owlfolio.sheet import layout
from owlfolio.sheet.context import new_build
from owlfolio.sheet.labels import Sheet
from owlfolio.sheet.sheets import dividends


def test_the_cells_the_app_reads_hold_what_layout_says() -> None:
    ctx = new_build()
    dividends.build(ctx)
    ws = ctx[Sheet.DIVIDENDS]
    ytd, ttm = str(ws[layout.DIV_YTD.a1].value), str(ws[layout.DIV_TTM.a1].value)
    assert ytd.startswith("=SUMIFS(")
    assert "DATE(YEAR(TODAY()),1,1)" in ytd
    assert ttm.startswith("=SUMIFS(")
    assert "EDATE(TODAY(),-12)" in ttm


@pytest.mark.parametrize("kind", KINDS)
def test_dividends_sheet_equals_the_old_build(kind: str, tmp_path: Path) -> None:
    built = built_digest(dividends.build, Sheet.DIVIDENDS, kind, tmp_path)
    assert built == stored_digest(Sheet.DIVIDENDS, kind)
