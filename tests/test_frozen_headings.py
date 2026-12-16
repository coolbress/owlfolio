"""The long tables keep their heading row in view while scrolling (#302).

Input, Settings and Check freeze the rows down to their table's heading, a band of
four short rows, which the phone app keeps. A sheet whose long table starts far down
(rebalance, performance), or that stacks short tables (currencies, dividends),
freezes nothing. The holdings sheet freezes three rows, its title bar, heading row and
totals row (#347): the phone app dropped its old eight-row band. The dashboard freezes its
header row, rows 1 and 2 (#498).
"""

from __future__ import annotations

import pytest

from owlfolio.sheet.labels import Sheet
from shared_builds import Builds

#: Rows frozen at the top of each visible sheet; a sheet not named freezes none.
FROZEN = {Sheet.INPUT: 4, Sheet.SETTINGS: 4, Sheet.CHECK: 4, Sheet.HOLDINGS_VIEW: 3,
          Sheet.DASHBOARD: 2}  # fmt: skip

#: A laptop's grid, in pixels, under the browser's bar and Google Sheets' menus,
#: toolbar, formula bar and sheet tabs: a 900-pixel-tall screen leaves about this.
LAPTOP_GRID_PX = 630
DEFAULT_ROW_PT = 15.75  # Google Sheets' 21-pixel row


def px(points: float | None) -> float:
    return (points or DEFAULT_ROW_PT) * 4 / 3


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_each_visible_sheet_freezes_the_rows_down_to_its_heading(builds: Builds, lang: str) -> None:
    wb = builds.read(lang, sample=True)
    assert len(wb.worksheets) == len(Sheet)
    for which, ws in zip(Sheet, wb.worksheets, strict=True):
        if ws.sheet_state != "visible":
            continue
        top = ws.freeze_panes
        rows = 0 if top is None else ws[top].row - 1
        assert rows == FROZEN.get(which, 0), f"{which}: frozen at {top}"


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_a_laptop_still_shows_ten_rows_under_the_frozen_band(builds: Builds, lang: str) -> None:
    """The frozen rows plus ten table rows fit a laptop's grid, so scrolling a long
    table still shows about ten of its rows under the headings."""
    wb = builds.read(lang, sample=True)
    for which, ws in zip(Sheet, wb.worksheets, strict=True):
        if which not in FROZEN:
            continue
        band = sum(px(ws.row_dimensions[r].height) for r in range(1, FROZEN[which] + 1))
        body = px(ws.row_dimensions[FROZEN[which] + 1].height)
        assert band + 10 * body <= LAPTOP_GRID_PX, f"{which}: band {band:.0f}px"
