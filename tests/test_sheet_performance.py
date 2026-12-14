"""The performance sheet ("성과") equals the old builder's, blank and sample, apart from the
history, whose formulas are read here as text (#50): Google Sheets is not run."""

from __future__ import annotations

from pathlib import Path

import pytest
from openpyxl import Workbook

from old_build import KINDS, built_digest, stored_digest
from owlfolio.sheet import layout
from owlfolio.sheet.digest import cells
from owlfolio.sheet.labels import DASHBOARD, Sheet, language, sheet_name
from owlfolio.sheet.sheets import performance
from owlfolio.sheet.sheets.guide import _lines
from shared_builds import Builds

TABLE = layout.PERF_TABLE
COUNT, _days = layout.DAILY_COUNT.ref(), layout.history


@pytest.fixture(scope="module")
def book(builds: Builds) -> Workbook:
    return builds.read("ko")


@pytest.mark.parametrize("kind", KINDS)
def test_performance_sheet_equals_the_old_build(kind: str, tmp_path: Path) -> None:
    built = built_digest(performance.build, Sheet.PERFORMANCE, kind, tmp_path)
    assert built == stored_digest(Sheet.PERFORMANCE, kind)


def test_one_formula_fills_the_table_newest_day_first(book: Workbook) -> None:
    ws = book[sheet_name(Sheet.PERFORMANCE)]
    _, _, earned, index, peak, drawdown = map(_days, layout.DAILY_RETURN_COLS)
    on = "'날짜별 자산'!"
    assert _days("B") == f"{on}$B$5:INDEX({on}$B$5:$B$1835,MAX({on}$A$3,1))"
    assert ws["B48"].value == (
        f'=ARRAYFORMULA(IF({COUNT}=0,"",SORT(LET(a,{_days("B")},n,{_days("C")},'
        f"HSTACK({_days('A')},a,n,a-n,{earned},{index},{peak},{drawdown},"
        f'IF(a>0,{_days("D")}/a,""))),1,FALSE)))'
    )
    # Anything typed in its way, or a merge, would stop it with an error.
    below = ws.iter_rows(min_row=48, max_row=TABLE.last_row, min_col=2, max_col=10)
    assert [c.coordinate for row in below for c in row if c.value is not None] == ["B48"]
    assert max(m.max_row for m in ws.merged_cells.ranges) < 48


def test_every_row_of_the_table_has_its_columns_formats(book: Workbook) -> None:
    ws = book[sheet_name(Sheet.PERFORMANCE)]
    first, last = ([ws[f"{c}{r}"].number_format for c in "BCDEFGHIJ"] for r in (48, TABLE.last_row))
    assert first == last
    assert first[0] == "yyyy-mm-dd"
    assert first[4] == "+0.00%;-0.00%;0.00%"


def test_the_charts_run_from_the_oldest_day(book: Workbook) -> None:
    """From the hidden sheet: the table runs the other way, and so would its chart."""
    ws, dash = book[sheet_name(Sheet.PERFORMANCE)], book[sheet_name(Sheet.DASHBOARD)]
    total, drawdown = _days("B"), _days(layout.DAILY_RETURN_COLS[-1])
    for chart, shown in ((ws["J9"], total), (ws["J12"], drawdown), (dash["L11"], total)):
        assert f"SPARKLINE({shown}," in str(chart.value)


def test_the_cards_read_the_history(book: Workbook) -> None:
    ws = book[sheet_name(Sheet.LISTS)]
    index, drawdown = _days(layout.DAILY_RETURN_COLS[3]), _days(layout.DAILY_RETURN_COLS[5])
    assert ws[layout.TWR.a1].value == f'=IF({COUNT}=0,"",INDEX({index},{COUNT})-1)'
    assert ws[layout.FROM_PEAK.a1].value == f'=IF({COUNT}=0,"",INDEX({drawdown},{COUNT}))'
    assert ws[layout.MAX_DRAWDOWN.a1].value == f'=IF({COUNT}=0,"",MIN({drawdown}))'


def test_a_fall_that_shows_as_zero_is_the_peak_on_the_card_and_the_dashboard(
    book: Workbook,
) -> None:
    """Less than 0.05% below shows as -0.0% (decided 2026-12-13): the cell the cards read
    keeps the fall itself."""
    now, most = layout.FROM_PEAK.ref(), layout.MAX_DRAWDOWN.ref()
    ws = book[sheet_name(Sheet.PERFORMANCE)]
    texts = [str(c.value) for c in cells(ws)]
    assert f'=IF({now}="","",IF({now}>-0.0005,0,{now}))' in texts
    assert any(f"TEXT(IF({most}>-0.0005,0,{most})," in v for v in texts)
    line = next(
        str(c.value)
        for c in cells(book[sheet_name(Sheet.DASHBOARD)])
        if DASHBOARD["dd_peak"] in str(c.value)
    )
    assert f'IF({now}>-0.0005,"{DASHBOARD["dd_peak"]}"' in line


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_line_above_the_table_fits_its_row(builds: Builds, lang: str) -> None:
    with language(lang):
        ws = builds.read(lang)[sheet_name(Sheet.PERFORMANCE)]
    width = sum(ws.column_dimensions[c].width for c in "BCDEFGHIJKLMN")
    assert _lines(str(ws["B46"].value), width, 9) * 13 <= ws.row_dimensions[46].height


def test_the_old_record_is_empty_and_no_formula_reads_it(book: Workbook) -> None:
    area = layout.RECORD
    ws = book[sheet_name(area.on)]
    record = ws[f"{area.first_col}{area.first_row}:{area.last_col}{area.last_row}"]
    assert all(c.value is None for row in record for c in row)
    text = [str(getattr(c.value, "text", c.value)) for s in book.worksheets for c in cells(s)]
    assert [v for v in text if v.startswith("=") and "환율과 목록'!$AB" in v] == []
