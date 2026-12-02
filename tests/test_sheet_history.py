"""The trade history sheet ("거래 내역"): the trades in date order, read-only (#40).

The tests read the built cells and formula. What the formula shows once Google
Sheets calculates it is not run here: import a shuffled sample to see it.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from openpyxl import load_workbook
from openpyxl.worksheet.worksheet import Worksheet

from old_build import KINDS, built_digest, stored_digest
from owlfolio.sheet import layout
from owlfolio.sheet.context import new_build
from owlfolio.sheet.labels import TRADES_CALC_HEADS, Sheet, sheet_name
from owlfolio.sheet.sheets import history

#: The columns a reader wants, as the heading row shows them, from column B.
HEADINGS = [
    "날짜", "계좌", "구분", "종목코드", "종목명", "수량", "단가", "수수료·세금",
    "정산금액\n(원)", "실현손익\n(원)", "메모", "입력\n행",
]  # fmt: skip


def built(tmp_path: Path, *, sample: bool = False) -> Worksheet:
    ctx = new_build(sample=sample)
    history.build(ctx)
    path = tmp_path / "history.xlsx"
    ctx.wb.save(path)
    ws = load_workbook(path)[sheet_name(Sheet.HISTORY)]
    assert isinstance(ws, Worksheet)
    return ws


@pytest.mark.parametrize("kind", KINDS)
def test_history_sheet_equals_its_stored_digest(kind: str, tmp_path: Path) -> None:
    built_now = built_digest(history.build, Sheet.HISTORY, kind, tmp_path)
    assert built_now == stored_digest(Sheet.HISTORY, kind)


def test_the_history_sheet_comes_right_after_the_input_sheet() -> None:
    names = new_build().wb.sheetnames
    assert names[names.index("입력") + 1] == "거래 내역"


def test_it_says_it_is_a_view_and_where_trades_are_written(tmp_path: Path) -> None:
    ws = built(tmp_path)
    assert ws["B4"].value == "보기 전용입니다. 거래를 적고 고치는 곳은 입력 시트입니다."


def test_a_new_sheet_shows_newest_first_and_offers_two_orders(tmp_path: Path) -> None:
    ws = built(tmp_path)
    assert (ws["B3"].value, ws["C3"].value) == ("정렬", "최신순")
    [choices] = ws.data_validations.dataValidation
    assert str(choices.sqref) == "C3"
    assert (choices.type, choices.formula1) == ("list", '"최신순,오래된순"')
    assert choices.showErrorMessage  # nothing but the two can be typed


def test_the_headings_are_the_columns_a_reader_wants(tmp_path: Path) -> None:
    ws = built(tmp_path)
    assert [c.value for c in ws[5]][1:13] == HEADINGS


def test_the_rows_are_formatted_and_nothing_below_them_is_hidden(tmp_path: Path) -> None:
    """As many rows as the input sheet styles; the list grows past them, so none is hidden."""
    ws = built(tmp_path)
    for r in (6, 1005):
        assert ws[f"B{r}"].number_format == "yyyy-mm-dd", r
        assert ws[f"J{r}"].number_format == '#,##0;-#,##0;"-"', r
    assert ws.freeze_panes == "A6"  # the choice and the headings stay in view
    assert not ws.sheet_format.zeroHeight
    assert not [r for r, d in ws.row_dimensions.items() if d.hidden]
    assert ws.column_dimensions["P"].hidden  # trimmed to the right, past two dark margins
    assert [ws.column_dimensions[c].width for c in "NO"] == [255, 255]


def formula(ws: Worksheet) -> str:
    return str(ws["B6"].value)


def calc(col: str) -> str:
    """A trades calculation column as the formula has to name it: open-ended, from row 5."""
    on = "'거래 계산'!"
    return f"{on}${col}$5:INDEX({on}${col}:${col},ROWS({on}${col}:${col}))"


@pytest.mark.parametrize("sample", [False, True])
def test_one_formula_fills_the_whole_list(sample: bool, tmp_path: Path) -> None:
    ws = built(tmp_path, sample=sample)
    formulas = [c.coordinate for row in ws.iter_rows() for c in row
                if str(c.value).startswith("=")]  # fmt: skip
    assert formulas == ["B6"]
    below = [c.coordinate for row in ws.iter_rows(min_row=6) for c in row if c.value is not None]
    assert below == ["B6"]


def test_it_sorts_a_filter_and_does_not_query(tmp_path: Path) -> None:
    text = formula(built(tmp_path))
    assert "SORT(FILTER(HSTACK(" in text
    assert "QUERY(" not in text


def test_each_column_shows_the_calculation_column_of_its_heading(tmp_path: Path) -> None:
    """The date, ticker code and so on, in the heading order; ranges grow with the input."""
    text = formula(built(tmp_path))
    day, kind = calc("A"), calc("C")
    area = layout.KIND_ALIASES  # the type's code shown as its name (#36)
    words, codes = (layout.column_area(area, c) for c in (area.first_col, area.last_col))
    name = f"IFNA(XLOOKUP(kinds,{codes},{words}),kinds)"
    shown = ["dates", calc("B"), name, calc("D"), calc("K"), calc("F"), calc("G"), calc("H"),
             calc("P"), calc("T"), calc("J")]  # fmt: skip
    assert f"LET(dates,{day},kinds,{kind}," in text
    assert f"HSTACK({','.join(shown)},INT(dates),ROW(dates)),keep)" in text
    assert "=ARRAYFORMULA(LET(" in text
    assert ",CHOOSECOLS(SORT(" in text
    # the date key (12) is not shown; the input row key (13) is, as the last column
    assert text.endswith(",1,2,3,4,5,6,7,8,9,10,11,13))))")
    named = [TRADES_CALC_HEADS[c] for c in "ABCDKFGHPTJ"]
    assert named == HEADINGS[:-1]  # the letters above are the columns the headings name


def test_only_rows_with_a_date_and_a_type_appear(tmp_path: Path) -> None:
    assert 'keep,((dates<>"")*(kinds<>""))>0,' in formula(built(tmp_path))


def test_the_date_is_the_first_key_and_the_input_row_the_second(tmp_path: Path) -> None:
    """Same-day trades keep their row order in both directions; a time of day is dropped,
    as the calculation's order key drops it.

    The keys are columns 12 and 13, named by number. As separate ranges, one trade would
    make each a single value, which SORT could read as a column number.
    """
    text = formula(built(tmp_path))
    assert ',keep),12,way="oldest",13,TRUE),' in text


def test_the_formula_reads_the_choice_as_an_internal_value(tmp_path: Path) -> None:
    text = formula(built(tmp_path))
    assert 'way,SWITCH($C$3,"최신순","newest","오래된순","oldest","newest"),' in text
    assert text.count("최신순") == text.count("오래된순") == 1  # only where it is translated


def test_the_last_column_shows_the_input_row_of_each_trade(tmp_path: Path) -> None:
    """The row key that orders same-day trades is also the number a reader looks for.

    The calculation sheet holds the input rows one for one, from the same first row, so
    its row number is the input sheet's.
    """
    ws = built(tmp_path)
    assert layout.TRADE_FIRST_ROW == 5  # the calculation's first row is the input's
    assert ws["M5"].value == "입력\n행"
    assert [ws[f"M{r}"].number_format for r in (6, 1005)] == ["0", "0"]
    assert "INT(dates),ROW(dates)),keep)" in formula(ws)  # the row is the list's own key
    assert (ws.column_dimensions["M"].width or 0) < 10  # a narrow column
    assert ws["M6"].value is None  # filled by the one formula, nothing typed there


def test_with_no_trades_it_shows_nothing_rather_than_an_error(tmp_path: Path) -> None:
    text = formula(built(tmp_path))
    assert "IF(SUM(--keep)=0,,CHOOSECOLS(" in text
    assert "IFERROR(" not in text  # a real error stays visible
