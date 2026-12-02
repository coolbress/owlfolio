"""The cell-style helpers set what the old builder set on each cell."""

from __future__ import annotations

import pytest
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.worksheet import Worksheet

from owlfolio.sheet import style
from owlfolio.sheet.context import new_build


@pytest.fixture
def ws() -> Worksheet:
    sheet = Workbook().active
    assert isinstance(sheet, Worksheet)
    return sheet


def test_font_and_fill_give_one_object_per_set_of_arguments() -> None:
    assert style.font(bold=True, color=style.ACCENT) is style.font(bold=True, color=style.ACCENT)
    assert style.fill(style.BG) is style.fill(style.BG)
    assert style.font(bold=True) is not style.font()
    assert style.aligned("left", wrap=True) is style.aligned("left", wrap=True)
    assert style.aligned(None) == Alignment(vertical="center")


def test_every_build_starts_from_a_remembering_workbook() -> None:
    wb = new_build().wb
    for name in style.STYLE_LISTS:
        assert type(getattr(wb, name)).__name__ == "_Remembering", name


def test_a_remembering_workbook_indexes_styles_as_openpyxl_does() -> None:
    """Remembering a style object changes no index: an equal new object gets the first's."""
    plain, remembering = Workbook(), Workbook()
    style.remember_styles(remembering)
    fonts = [style.font(), Font(name=style.FONT, size=10, color=style.TEXT), style.font(bold=True)]
    for wb in (plain, remembering):
        sheet = wb.active
        assert isinstance(sheet, Worksheet)
        for row, f in enumerate([*fonts, fonts[0], fonts[2]], start=1):
            sheet.cell(row, 1).font = f
            sheet.cell(row, 1).fill = style.fill(style.PANEL if row % 2 else style.BG)
            sheet.cell(row, 1).border = style.BOX
            sheet.cell(row, 1).alignment = Alignment(horizontal="center")
    for one, other in zip(plain["Sheet"]["A"], remembering["Sheet"]["A"], strict=True):
        assert list(one._style) == list(other._style)
    for name in style.STYLE_LISTS:
        assert list(getattr(plain, name)) == list(getattr(remembering, name)), name


def test_put_styles_by_kind_and_keeps_value_when_none(ws: Worksheet) -> None:
    ws["B2"].value = "kept"
    c = style.put(ws, "B2", None, style.F_KRW, kind="input", align="center")
    assert c.value == "kept"
    assert c.fill.start_color.rgb == "00" + style.INPUT_BG
    assert c.font.color is not None
    assert c.font.color.rgb == "00" + style.INPUT_FG
    assert c.font.name == style.FONT
    assert c.number_format == style.F_KRW
    assert c.alignment.horizontal == "center"
    assert c.border == style.BOX


def test_put_colour_and_bold_override_the_kind(ws: Worksheet) -> None:
    c = style.put(ws, "A1", "=1", color=style.UP, bold=True)
    assert c.value == "=1"
    assert c.fill.start_color.rgb == "00" + style.PANEL
    assert c.font.bold
    assert c.font.color is not None
    assert c.font.color.rgb == "00" + style.UP


def test_put_refuses_a_merged_cell(ws: Worksheet) -> None:
    ws.merge_cells("A1:B1")
    with pytest.raises(TypeError, match="B1"):
        style.put(ws, "B1", 1)


def test_header_writes_a_styled_row(ws: Worksheet) -> None:
    style.header(ws, 4, 2, ["a", "b"], height=56)
    assert [ws["B4"].value, ws["C4"].value] == ["a", "b"]
    assert ws["C4"].fill.start_color.rgb == "00" + style.HEAD
    assert ws["C4"].alignment.wrap_text
    assert ws.row_dimensions[4].height == 56


def test_title_and_sub(ws: Worksheet) -> None:
    style.title(ws, "T", "S")
    assert (ws["A1"].value, ws["A2"].value) == ("T", "S")
    assert ws["A1"].font.size == 16


def test_paint_covers_the_block_and_hides_the_grid(ws: Worksheet) -> None:
    style.paint(ws, 2, 3)
    assert ws.sheet_view.showGridLines is False
    assert ws["C2"].fill.start_color.rgb == "00" + style.BG
    assert ws["D3"].fill.fill_type is None


def test_updown_adds_the_rise_rule_then_the_fall_rule(ws: Worksheet) -> None:
    style.updown(ws, "A1:A9")
    rules = [r for cf in ws.conditional_formatting for r in cf.rules]
    assert [(r.operator, r.formula) for r in rules] == [
        ("greaterThan", ["0"]),
        ("lessThan", ["0"]),
    ]


def test_when_is_a_formula_rule_with_its_fill(ws: Worksheet) -> None:
    rule = style.when('$C5="x"', style.warn_font(), style.fill(style.WARN))
    assert (rule.type, rule.formula) == ("expression", ['$C5="x"'])
    assert rule.dxf is not None
    assert isinstance(rule.dxf.fill, PatternFill)
    assert rule.dxf.fill.fgColor.rgb == "00" + style.WARN


def test_heads_and_widths(ws: Worksheet) -> None:
    style.heads(ws, {"AB": "줄 번호"})
    style.widths(ws, [13, 10])
    assert ws["AB4"].value == "줄 번호"
    assert ws.column_dimensions["AB"].width == 14
    assert ws.row_dimensions[4].height == 44
    assert (ws.column_dimensions["A"].width, ws.column_dimensions["B"].width) == (13, 10)
