"""The rebalance sheet ("리밸런싱") equals the old builder's, blank and sample."""

from __future__ import annotations

from pathlib import Path

import pytest
from openpyxl.worksheet.worksheet import Worksheet

from old_build import KINDS, built_digest, stored_digest
from owlfolio.sheet import layout
from owlfolio.sheet.context import new_build
from owlfolio.sheet.labels import Sheet
from owlfolio.sheet.layout import Hold
from owlfolio.sheet.sheets import dashboard, holdings, rebalance
from owlfolio.sheet.style import INPUT_FG


def test_the_cells_the_dashboard_reads_hold_what_layout_says() -> None:
    ctx = new_build()
    rebalance.build(ctx)
    ws = ctx[Sheet.REBALANCE]
    first = layout.RB_VERDICT.first_row
    assert str(ws[layout.RB_TARGET_SUM.a1].value).startswith("=SUM(")
    assert f"INDEX({layout.holdings(Hold.NAME)}," in str(ws[layout.RB_FURTHEST.a1].value)
    assert f"INDEX({layout.holdings(Hold.RB_GAP)}," in str(ws[layout.RB_FURTHEST_GAP.a1].value)
    assert ws[layout.RB_TOLERANCE.a1].value == 0.01
    col = layout.RB_VERDICT.first_col
    verdicts = [ws[f"{col}{r}"].value for r in (first, layout.RB_VERDICT.last_row)]
    assert all('"매수"' in str(v) for v in verdicts)
    assert ws[f"{col}{layout.RB_VERDICT.last_row + 1}"].value is None
    assert "거래에 처음 나온 순서로" in str(ws[f"B{layout.RB_LAST_ROW}"].value)


def _rebalance_and_holdings() -> tuple[Worksheet, Worksheet]:
    ctx = new_build()
    holdings.build(ctx)
    rebalance.build(ctx)
    return ctx[Sheet.REBALANCE], ctx[Sheet.HOLDINGS]


def test_a_code_held_after_fifty_sold_out_takes_the_first_row() -> None:
    """50 codes bought and sold out, then a 51st held (#299): a sold-out code with no target
    takes no row, so the 51st is the table's first row, whatever its holdings slot."""
    ws, hs = _rebalance_and_holdings()
    a, f, w = (holdings.h(c) for c in (Hold.CODE, Hold.QTY, Hold.TARGET))
    order = str(hs[f"{Hold.RB_ORDER}{layout.HOLDING_FIRST_ROW}"].value)
    # Only a code held now or given a target counts; the count runs in holdings order.
    assert f'({a}<>"")*((({f}>0)+({w}<>""))>0)' in order
    assert "SCAN(0," in order
    first, last = layout.RB_VERDICT.first_row, layout.RB_VERDICT.last_row
    pick = str(ws[f"{rebalance.PICK}{first}"].value)
    assert pick.startswith(f"=IFERROR(MATCH(1,{layout.holdings(Hold.RB_ORDER)},0),0)")
    assert f"MATCH({last - first + 1}," in str(ws[f"{rebalance.PICK}{last}"].value)
    # The row's name is read through that pick, not from the holdings row of the same rank.
    assert f"INDEX({layout.holdings(Hold.NAME)},${rebalance.PICK}{first})" in str(
        ws[f"B{first}"].value
    )


def test_every_total_reads_all_holdings_slots_not_the_table() -> None:
    """More than 50 codes qualify (#299): what the sheet works out above and beside the table,
    and the dashboard's rebalancing line, read all 200 holdings slots."""
    ws, _ = _rebalance_and_holdings()
    first, last = layout.RB_VERDICT.first_row, layout.RB_VERDICT.last_row
    targets = layout.holdings(Hold.TARGET)
    assert ws[layout.RB_TARGET_SUM.a1].value == f"=SUM({targets})"
    assert ws["C4"].value == f"=MAX(0,1-SUM({targets}))"
    assert layout.holdings(Hold.RB_DIST) in str(ws[layout.RB_FURTHEST.a1].value)
    assert layout.holdings(Hold.RB_GAP) in str(ws[layout.RB_FURTHEST_GAP.a1].value)
    assert layout.holdings(Hold.RB_GAP) in str(ws["I4"].value)
    assert layout.holdings(Hold.RB_GAP) in str(ws["I5"].value)
    assert f"SUMIFS({targets},{layout.holdings(Hold.CLASS)},B9)" in str(ws["D9"].value)
    assert f"SUM({layout.holdings(Hold.RB_NEED)})" in str(ws[f"M{first}"].value)
    # A row's gap and need are the same cells the totals sum, so they cannot drift apart.
    pick = f"${rebalance.PICK}{first})"
    assert f"INDEX({layout.holdings(Hold.RB_GAP)},{pick}" in str(ws[f"I{first}"].value)
    assert f"INDEX({layout.holdings(Hold.RB_NEED)},{pick}" in str(ws[f"P{first}"].value)
    table = (f"{first}:", f"{last})", f"${last})")
    for at in ("B4", "C4", "D9", "G4", "G5", "I4", "I5", f"M{first}"):
        assert not any(rows in str(ws[at].value) for rows in table), at
    dash = new_build()
    dashboard.build(dash)
    lines = [str(c.value) for row in dash[Sheet.DASHBOARD].iter_rows() for c in row]
    assert any(layout.holdings(Hold.RB_GAP) in v for v in lines)
    assert not any(layout.RB_GAP.ref() in v for v in lines)


def test_the_footer_counts_the_codes_left_out_only_when_there_are_any() -> None:
    ws, _ = _rebalance_and_holdings()
    foot = str(ws[f"B{layout.RB_LAST_ROW}"].value)
    n = f"MAX({layout.holdings(Hold.RB_ORDER)})"
    assert foot.startswith(f'=IF({n}>{rebalance.SHOWN},{n}-{rebalance.SHOWN}&"')
    assert "종목은 표에 없지만" in foot
    # A conditional format reaches another sheet only through INDIRECT.
    rules = [r for cf in ws.conditional_formatting if f"B{layout.RB_LAST_ROW}" in str(cf.sqref)
             for r in cf.rules]  # fmt: skip
    assert len(rules) == 1
    assert rules[0].formula[0].startswith("MAX(INDIRECT(")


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
