"""The digest sees what must stay identical and nothing else."""

from __future__ import annotations

from pathlib import Path

import pytest
from openpyxl import Workbook
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.formula import ArrayFormula
from openpyxl.worksheet.worksheet import Worksheet

from owlfolio.sheet import style
from owlfolio.sheet.context import new_build
from owlfolio.sheet.digest import cells, compare, digest, lines, main, sheets
from owlfolio.sheet.labels import Sheet


def sheet() -> tuple[Workbook, Worksheet]:
    wb = Workbook()
    ws = wb.active
    assert isinstance(ws, Worksheet)
    ws["A1"], ws["B2"] = "=1+1", 3
    return wb, ws


def test_lines_cover_values_validations_and_formats() -> None:
    _, ws = sheet()
    dv = DataValidation(type="list", formula1='"a,b"', allow_blank=True)
    dv.add("C1:C9")
    ws.add_data_validation(dv)
    ws.conditional_formatting.add("A1:A9", style.when("$A1>0"))
    got = lines(ws)
    assert got[:2] == ["cell A1 str:'=1+1'", "cell B2 int:3"]
    assert got[2].startswith("validation C1:C9 list None '\"a,b\"' None blank=True")
    assert got[3] == "format A1:A9 expression None ['$A1>0']"


def test_a_walk_gives_the_cells_held_row_by_row_and_makes_none() -> None:
    ws = new_build()[Sheet.LISTS]
    for at in ("B900", "ZZ1", "A1"):
        ws[at] = at
    ws["C2"].number_format = "0"  # a style alone
    assert [c.coordinate for c in cells(ws)] == ["A1", "ZZ1", "C2", "B900"]
    lines(ws)
    assert len(ws._cells) == 4


def test_validation_behaviour_changes_the_digest() -> None:
    _, ws = sheet()
    dv = DataValidation(type="list", formula1='"a,b"')
    dv.add("C1")
    ws.add_data_validation(dv)
    before = digest(ws)
    for field, value in (("showDropDown", True), ("errorStyle", "warning"), ("prompt", "x")):
        setattr(dv, field, value)
        assert digest(ws) != before, field
        before = digest(ws)


def test_a_value_without_stable_text_is_refused() -> None:
    _, ws = sheet()
    ws["A1"].value = ArrayFormula("A1", "=1")
    with pytest.raises(TypeError, match="ArrayFormula"):
        lines(ws)


def test_styles_do_not_change_the_digest() -> None:
    _, ws = sheet()
    before = digest(ws)
    style.put(ws, "A1", None, style.F_KRW, kind="input", bold=True)
    assert digest(ws) == before


def test_a_changed_value_changes_the_digest() -> None:
    _, ws = sheet()
    before = digest(ws)
    ws["B2"] = 3.0
    assert digest(ws) != before


def test_compare_reports_same_and_different(tmp_path: Path) -> None:
    old, ws = sheet()
    new, ws2 = sheet()
    assert compare(old, new)[1].endswith(")")
    ws2["A1"] = "=1+2"
    report = compare(old, new)
    assert report[0] == "sheets: same"
    assert report[1] == f"{ws.title}: DIFFERENT"
    assert "  +cell A1 str:'=1+2'" in report
    old.save(tmp_path / "old.xlsx")
    new.save(tmp_path / "new.xlsx")
    assert main([str(tmp_path / "old.xlsx"), str(tmp_path / "old.xlsx")]) == 0
    assert main([str(tmp_path / "old.xlsx"), str(tmp_path / "new.xlsx")]) == 1
    assert main([]) == 2


def test_new_build_has_every_sheet_by_final_name() -> None:
    blank, sample = new_build(), new_build(sample=True)
    assert Sheet.CHECK not in blank.sheets
    assert sheets(sample.wb)[9] == "검증 visible"
    assert len(sample.wb.worksheets) == len(Sheet) == len(blank.wb.worksheets) + 1
    assert sample[Sheet.INPUT].sheet_properties.tabColor is not None
