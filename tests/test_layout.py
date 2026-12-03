"""layout.py holds every position the old Apps Script and README name, once each.

The expected values are copied from the prototype's `server.gs` and
`record.gs` (their constants and `getRange` calls), so a move in layout.py that
the script would not follow fails here. The script's dollar rate (B25 of the
lists sheet) and dollar total (G3 of the currency sheet) are gone since #38.
"""

from __future__ import annotations

import pytest
from openpyxl.utils import column_index_from_string

from owlfolio.sheet import layout
from owlfolio.sheet.labels import Sheet
from owlfolio.sheet.layout import Area, Cell

# (sheet, A1 as the script reads it, the layout name that owns it)
SCRIPT_POSITIONS = [
    (Sheet.LISTS, "B14:B25", layout.CORE),
    (Sheet.LISTS, "B14", layout.TRACK_CASH),
    (Sheet.LISTS, "B16", layout.TOTAL),
    (Sheet.LISTS, "B17", layout.NET_IN),
    (Sheet.LISTS, "H5:H13", layout.KIND_LIST),
    (Sheet.LISTS, "F5:F14", layout.ACCOUNT_LIST),
    (Sheet.LISTS, "A5:A10", layout.CURRENCY_LIST),
    (Sheet.LISTS, "S5:V16", layout.MONTHS),
    (Sheet.INPUT, "AD5", layout.GOAL),  # AA5 before #47's hidden columns and price per unit
    (Sheet.DIVIDENDS, "B4", layout.DIV_YTD),
    (Sheet.DIVIDENDS, "C4", layout.DIV_TTM),
    (Sheet.DASHBOARD, "B2", layout.WARNING),
    (Sheet.DASHBOARD, "B15:D20", layout.SIGNALS),
    (Sheet.DASHBOARD, "B38:D41", layout.PARTS),
]


@pytest.mark.parametrize(("on", "a1", "pos"), SCRIPT_POSITIONS)
def test_script_positions(on: Sheet, a1: str, pos: Cell | Area) -> None:
    assert (pos.on, pos.a1) == (on, a1)


def test_input_rows_and_columns() -> None:
    # server.gs: IN_FIRST_ROW = 5, IN_COLS = 12 (A to L); #34 dropped name and class: 10 (A to J);
    # #47 added the hidden order and ID columns: 12 again (A to L, B and D hidden)
    assert layout.TRADE_COLS.on is Sheet.INPUT
    assert layout.TRADE_COLS.first_row == layout.TRADE_FIRST_ROW == 5
    assert (layout.TRADE_COLS.first_col, layout.TRADE_COLS.cols) == ("A", 12)
    assert layout.In.HIDDEN == ("B", "D")
    assert layout.TRADE_LAST_ROW == 1004


def test_holdings_rows_and_columns() -> None:
    # record.gs: HOLD_FIRST_ROW = 5, HOLD_ROWS = 200, COL_LIVE = 32 and the three after it
    # server.gs: getRange(HOLD_FIRST_ROW, 1, HOLD_ROWS, 38)
    read, saved = layout.HOLDING_READ, layout.HOLDING_SAVED
    assert read.on is saved.on is Sheet.HOLDINGS
    assert (read.first_col, read.first_row, read.rows, read.cols) == ("A", 5, 200, 38)
    assert column_index_from_string(layout.HOLDING_LIVE) == 32
    assert column_index_from_string(saved.first_col) == 33
    assert (saved.first_row, saved.rows, saved.cols) == (5, 200, 3)


def test_currency_rows_and_columns() -> None:
    # record.gs: FX_FIRST_ROW = 5, FX_ROWS = 12, COL_FX_AUTO = 23, COL_FX_SAVED = 24 (and Y)
    # server.gs: getRange(5, 1, FX_ROWS, 8)
    read, saved = layout.CURRENCY_READ, layout.CURRENCY_SAVED
    assert read.on is saved.on is Sheet.CURRENCIES
    assert (read.first_col, read.first_row, read.rows, read.cols) == ("A", 5, 12, 8)
    assert saved.first_row == 5
    assert column_index_from_string(layout.CURRENCY_LIVE) == 23
    assert column_index_from_string(saved.first_col) == 24
    assert (saved.rows, saved.cols) == (12, 2)


def test_record_rows() -> None:
    # record.gs: REC_FIRST_ROW = 47, REC_ROWS = 500, COL_REC = 2, three columns written
    rec = layout.RECORD
    assert rec.on is Sheet.PERFORMANCE
    assert (column_index_from_string(rec.first_col), rec.first_row, rec.rows, rec.cols) == (
        2,
        47,
        500,
        3,
    )
    # The columns the sheet names for the script's three are the same three.
    assert (rec.first_col, rec.last_col) == (layout.Rec.DAY, layout.Rec.NET_IN)


def test_every_position_is_defined_once() -> None:
    positions = [v for v in vars(layout).values() if isinstance(v, Cell | Area)]
    keys = [(p.on, p.a1) for p in positions]
    assert len(keys) == len(set(keys))


def test_refs_name_the_sheet_on_both_ends() -> None:
    assert layout.TOTAL.ref() == "'환율과 목록'!$B$16"
    assert layout.KIND_LIST.ref() == "'환율과 목록'!$H$5:$H$13"
    assert layout.MANUAL_FX.ref() == "'입력'!$AC$9:$AD$13"
    assert layout.column(Sheet.TRADES, "D", 5) == (
        "'거래 계산'!$D$5:INDEX('거래 계산'!$D:$D,ROWS('거래 계산'!$D:$D))"
    )
