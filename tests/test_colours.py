"""#35: a rise is green and a fall is red, and the two colours mark data only.

Read from the whole built workbook: every cell's font, every conditional
format and every in-cell chart option.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path

import pytest
from openpyxl import Workbook

from old_build import KINDS
from owlfolio.sheet import layout, style
from owlfolio.sheet.digest import cells
from owlfolio.sheet.labels import Sheet, sheet_name
from owlfolio.sheet.layout import Check
from shared_builds import Builds

GREEN, RED, ALERT, AMBER = "22C55E", "EF4444", "FF6B6B", "FFA028"
#: The old rise and fall colours, and the map tiles' shades of them.
OLD = ("FF433D", "4C8DFF", "9E1F1B", "4D1513", "1747A6", "112A5C")


@pytest.fixture(scope="module", params=KINDS)
def wb(request: pytest.FixtureRequest, builds: Builds) -> Workbook:
    return builds.read("ko", sample=request.param == "sample")


def used_colours(wb: Workbook) -> Iterator[tuple[str, str]]:
    """Every colour a cell, a conditional format or a cell's text uses, with its place."""
    for ws in wb.worksheets:
        for c in cells(ws):
            for colour in (c.font.color, c.fill.start_color):
                if colour is not None and isinstance(colour.rgb, str):
                    yield f"{ws.title}!{c.coordinate}", colour.rgb[-6:]
            if isinstance(c.value, str):
                for old in OLD:
                    if old in c.value.upper():
                        yield f"{ws.title}!{c.coordinate} text", old
        for cf in ws.conditional_formatting:
            for rule in cf.rules:
                dxf = rule.dxf
                if dxf is None:
                    continue
                if dxf.font is not None and dxf.font.color is not None:
                    yield f"{ws.title}!{cf.sqref} font", dxf.font.color.rgb[-6:]
                if dxf.fill is not None:
                    yield f"{ws.title}!{cf.sqref} fill", dxf.fill.fgColor.rgb[-6:]


def font_rules(wb: Workbook, sheet: Sheet, sqref: str) -> list[tuple[str, str]]:
    """The range's conditional formats as (first formula, font colour)."""
    return [
        (rule.formula[0], rule.dxf.font.color.rgb[-6:])
        for cf in wb[sheet_name(sheet)].conditional_formatting
        if str(cf.sqref) == sqref
        for rule in cf.rules
    ]


def fill_rules(wb: Workbook) -> dict[str, list[tuple[str, str]]]:
    """Each dashboard range's conditional formats as (first formula, fill colour)."""
    return {
        str(cf.sqref): [(r.formula[0], r.dxf.fill.fgColor.rgb[-6:]) for r in cf.rules if r.dxf.fill]
        for cf in wb[sheet_name(Sheet.DASHBOARD)].conditional_formatting
    }


def test_the_ground_and_the_panel_are_the_brands_night_and_panel(wb: Workbook) -> None:
    """#466: a panel is told from the ground; both are the values in brand/BRAND.md."""
    brand = Path(__file__).parent.parent.joinpath("brand", "BRAND.md").read_text()
    night = re.search(r"\| Night \| `#(\w{6})`", brand)
    panel = re.search(r"\| Panel \| `#(\w{6})`", brand)
    assert night
    assert panel
    assert (night[1], panel[1]) == (style.BG, style.PANEL)
    fills = {colour for _, colour in used_colours(wb)}
    assert {style.BG, style.PANEL} <= fills
    assert "0D0D0D" not in fills  # the old panel


def test_a_rise_is_the_brand_green_and_a_fall_the_brand_red() -> None:
    assert (style.UP, style.DOWN) == (GREEN, RED)


def test_nothing_uses_the_old_up_or_down_colours(wb: Workbook) -> None:
    assert [(at, colour) for at, colour in used_colours(wb) if colour in OLD] == []


def test_todays_map_tiles_are_green_above_zero_and_red_below(wb: Workbook) -> None:
    """Each tile's fill follows its change: the brand's green or red, brighter from 2%."""
    shades = [style.TILE_UP_BIG, style.TILE_UP, style.TILE_DOWN_BIG, style.TILE_DOWN]
    rules = fill_rules(wb)
    for row in (62, 64):
        for col, end in zip("BDFHJ", "CEGIK", strict=True):
            at = f"N(${col}${row + 1})"
            assert rules[f"{col}{row}:{end}{row + 1}"] == list(
                zip((f"{at}>=0.02", f"{at}>0", f"{at}<=-0.02", f"{at}<0"), shades, strict=True)
            )
    # The monthly map (#498): the same shades, on the sign of the amount on the lists sheet.
    months = rules["N63:Y65"]
    assert [shade for _, shade in months] == shades
    assert [">0" in f for f, _ in months] == [True, True, False, False]
    assert ["<0" in f for f, _ in months] == [False, False, True, True]


def test_a_trades_realised_gain_is_green_or_red(wb: Workbook) -> None:
    """On the input sheet's check columns, since the trade history is gone (#47)."""
    col, first, last = Check.REALIZED_KRW, layout.TRADE_FIRST_ROW, layout.TRADE_LAST_ROW
    assert font_rules(wb, Sheet.INPUT, f"{col}{first}:{col}{last}") == [("0", GREEN), ("0", RED)]


def test_the_in_cell_charts_draw_a_rise_green_and_a_fall_red(wb: Workbook) -> None:
    ws = wb[sheet_name(Sheet.LISTS)]

    def option(name: str) -> dict[str, object]:
        area = layout.SPARK[name]
        return {
            str(ws[f"{area.first_col}{r}"].value): ws[f"{area.last_col}{r}"].value
            for r in range(area.first_row, area.last_row + 1)
        }

    assert option("up")["color1"] == f"#{GREEN}"
    assert option("down")["color1"] == f"#{RED}"
    assert option("down_rtl")["color1"] == f"#{RED}"
    assert option("col")["negcolor"] == f"#{RED}"
    assert (option("colpl")["color"], option("colpl")["negcolor"]) == (f"#{GREEN}", f"#{RED}")


def test_buy_and_sell_share_the_accent_colour(wb: Workbook) -> None:
    """Decided: both mark a row to act on; red stays for falls and warnings."""
    assert style.TRADE_CALL == style.ACCENT == AMBER
    # A gap beyond the tolerance either way, not the verdict's word (#36); an empty
    # tolerance is 0, as the verdict reads it.
    assert font_rules(wb, Sheet.REBALANCE, layout.RB_VERDICT.a1) == [
        ("AND(ISNUMBER($I23),ABS($I23)>N($M$4))", AMBER),
    ]


def test_gaps_and_trade_amounts_are_not_coloured_as_rises_and_falls(wb: Workbook) -> None:
    """Decided: a gap to a target and an amount to trade keep the text colour."""
    ws = wb[sheet_name(Sheet.REBALANCE)]
    first, last = layout.RB_VERDICT.first_row, layout.RB_VERDICT.last_row
    cells = [f"E{r}" for r in range(9, 20)]
    cells += [f"{col}{r}" for col in "IKL" for r in range(first, last + 1)]
    ruled = [at for at in cells if any(at in cf.cells for cf in ws.conditional_formatting)]
    assert ruled == []
    assert {ws[at].font.color.rgb[-6:] for at in cells} == {style.TEXT}


def test_a_row_with_nothing_to_do_is_dim(wb: Workbook) -> None:
    """A keep verdict matches no rule, so it shows in the cell's own muted, regular font."""
    ws = wb[sheet_name(Sheet.REBALANCE)]
    verdicts = layout.RB_VERDICT
    for r in range(verdicts.first_row, verdicts.last_row + 1):
        font = ws[f"{verdicts.first_col}{r}"].font
        assert (font.color.rgb[-6:], bool(font.bold)) == (style.MUTED, False), r
    rules = [
        rule
        for cf in ws.conditional_formatting
        if str(cf.sqref) == verdicts.a1
        for rule in cf.rules
    ]
    assert [bool(rule.dxf.font.bold) for rule in rules] == [True]


def test_a_warning_has_its_own_red_not_a_data_colour(wb: Workbook) -> None:
    inputs = wb[sheet_name(Sheet.INPUT)]
    check = inputs[f"{Check.MESSAGE}{layout.TRADE_FIRST_ROW}"]
    assert check.font.color.rgb[-6:] == ALERT
    # The watch list's tags (#498) are no data colour: 1, caution, is a filled white tag.
    signals = layout.SIGNAL_CODES.a1
    tags = [("1", "000000"), ("2", style.TEXT), ("3", style.MUTED)]
    assert font_rules(wb, Sheet.DASHBOARD, signals) == tags
    ws = wb[sheet_name(Sheet.DASHBOARD)]
    rules = [r for cf in ws.conditional_formatting if str(cf.sqref) == signals for r in cf.rules]
    assert [r.dxf.fill.fgColor.rgb[-6:] for r in rules if r.dxf.fill] == [style.TEXT]
    assert font_rules(wb, Sheet.REBALANCE, layout.RB_TARGET_SUM.a1) == [("1.0005", ALERT)]
    assert wb[sheet_name(Sheet.DASHBOARD)][layout.WARNING.a1].font.color.rgb[-6:] == ALERT
