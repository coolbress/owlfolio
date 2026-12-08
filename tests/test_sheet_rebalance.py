"""The rebalance sheet ("리밸런싱") equals the old builder's, blank and sample."""

from __future__ import annotations

from pathlib import Path

import pytest

from old_build import KINDS, built_digest, stored_digest
from owlfolio.sheet import layout
from owlfolio.sheet.context import new_build
from owlfolio.sheet.labels import Sheet
from owlfolio.sheet.sheets import rebalance
from owlfolio.sheet.style import INPUT_FG


def test_the_cells_the_dashboard_reads_hold_what_layout_says() -> None:
    ctx = new_build()
    rebalance.build(ctx)
    ws = ctx[Sheet.REBALANCE]
    first = layout.RB_VERDICT.first_row
    assert str(ws[layout.RB_TARGET_SUM.a1].value).startswith(f"=SUM(F{first}:F")
    assert f"INDEX(B{first}:B" in str(ws[layout.RB_FURTHEST.a1].value)
    assert f"INDEX(I{first}:I" in str(ws[layout.RB_FURTHEST_GAP.a1].value)
    assert ws[layout.RB_TOLERANCE.a1].value == 0.01
    col = layout.RB_VERDICT.first_col
    verdicts = [ws[f"{col}{r}"].value for r in (first, layout.RB_VERDICT.last_row)]
    assert all('"매수"' in str(v) for v in verdicts)
    assert ws[f"{col}{layout.RB_VERDICT.last_row + 1}"].value is None
    assert str(ws[f"B{layout.RB_LAST_ROW}"].value).startswith("거래에 처음 나온 순서로")


def test_no_cell_is_in_the_blue_of_a_cell_to_type() -> None:
    """The target weights are copies (#47, decided 2026-12-05): blue marks only what a person
    types, on the input and settings sheets, as the guide says."""
    ctx = new_build()
    rebalance.build(ctx)
    cells = ctx[Sheet.REBALANCE].iter_rows()
    blue = [c.coordinate for row in cells for c in row if c.font.color and c.font.color.rgb
            and str(c.font.color.rgb).endswith(INPUT_FG)]  # fmt: skip
    assert blue == []


@pytest.mark.parametrize("kind", KINDS)
def test_rebalance_sheet_equals_the_old_build(kind: str, tmp_path: Path) -> None:
    built = built_digest(rebalance.build, Sheet.REBALANCE, kind, tmp_path)
    assert built == stored_digest(Sheet.REBALANCE, kind)
