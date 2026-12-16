"""The last step of a build: hide the calculation sheets and trim the views.

A visible sheet gets a dark margin around what it uses, wide and tall enough
that a large window shows no white, and everything beyond it hidden. The
input sheet trims itself (to the right only, so trades can be added below);
the calculation sheets are not trimmed, because their formulas grow downward.
"""

from __future__ import annotations

from openpyxl.utils import get_column_letter
from openpyxl.worksheet.dimensions import ColumnDimension
from openpyxl.worksheet.worksheet import Worksheet

from . import layout
from .context import Build
from .labels import Sheet
from .style import BG, fill, font

HIDDEN = (Sheet.TRADES, Sheet.HOLDINGS, Sheet.CURRENCIES, Sheet.PAST_RATES,
          Sheet.PAST_CLOSES, Sheet.DAILY_ASSETS, Sheet.WEEKLY_ASSETS, Sheet.WEEKLY_BENCH,
          Sheet.LISTS, Sheet.CONTRACT)  # fmt: skip
MARGIN_COLS, MARGIN_ROWS = 2, 3  # columns 255 characters wide, rows 409 points high
GOOGLE_ROWS = 1000  # Google Sheets makes this many rows; the rest are hidden too

#: Each visible sheet's last row and column in use.
IN_USE: dict[Sheet, tuple[int, int]] = {
    Sheet.DASHBOARD: (layout.DASH_LAST_ROW, 16),
    Sheet.HOLDINGS_VIEW: (layout.HV_LAST_ROW, 19),
    Sheet.CURRENCY_VIEW: (layout.CV_LAST_ROW, 14),
    Sheet.DIVIDENDS: (layout.DIV_LAST_ROW, 24),
    Sheet.REBALANCE: (layout.RB_LAST_ROW, 17),
    Sheet.PERFORMANCE: (layout.PERF_TABLE.last_row, 14),
    Sheet.GUIDE: (layout.GD_LAST_ROW, 11),
}


def trim(ws: Worksheet, last_row: int, last_col: int, *, headings: bool = False) -> None:
    """Give the used block a dark margin and hide everything beyond it."""
    end_row, end_col = last_row + MARGIN_ROWS, last_col + MARGIN_COLS
    base_fill, base_font = fill(BG), font()
    for row in ws.iter_rows(min_row=1, max_row=end_row, min_col=1, max_col=end_col):
        for c in row:
            if c.fill.fill_type is None:
                c.fill, c.font = base_fill, base_font
    for r in range(1, last_row + 1):  # the rows in use get an explicit height
        if ws.row_dimensions[r].height is None:
            ws.row_dimensions[r].height = 16
    for r in range(last_row + 1, end_row + 1):
        ws.row_dimensions[r].height = 409
        ws.row_dimensions[r].hidden = False
    for k in range(last_col + 1, end_col + 1):
        ws.column_dimensions[get_column_letter(k)].width = 255
    first = get_column_letter(end_col + 1)
    ws.column_dimensions[first] = ColumnDimension(ws, index=first, min=end_col + 1, max=16384,
                                                  hidden=True)  # fmt: skip
    ws.sheet_format.zeroHeight = True  # rows without a setting are hidden
    for r in range(end_row + 1, max(GOOGLE_ROWS, ws.max_row) + 1):
        ws.row_dimensions[r].hidden = True
    ws.sheet_view.showRowColHeaders = headings  # no A, B, C / 1, 2, 3 on a view (Excel)


def finalize(ctx: Build) -> None:
    for which in HIDDEN:
        ctx[which].sheet_state = "hidden"
    for which, (last_row, last_col) in IN_USE.items():
        trim(ctx[which], last_row, last_col)
