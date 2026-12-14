"""Each lint rule fails on its own mistake and passes the forms the builder writes."""

from __future__ import annotations

import pytest
from openpyxl import Workbook
from openpyxl.formatting.rule import FormulaRule

from owlfolio.sheet.lint import Problem, lint

GOOD_OPEN = "'In'!$D$5:INDEX('In'!$D:$D,ROWS('In'!$D:$D))"


def book(formula: str, *, own: str = "Calc", rows: dict[str, int] | None = None) -> Workbook:
    """A workbook with sheets Calc and In; `formula` goes in Calc!A1."""
    wb = Workbook()
    calc = wb.active
    assert calc is not None
    calc.title = "Calc"
    wb.create_sheet("In")
    for name, last in (rows or {}).items():
        wb[name].cell(last, 1, 0)
    wb[own]["A1"] = formula
    return wb


def rules(wb: Workbook) -> list[str]:
    return [p.rule for p in lint(wb)]


@pytest.mark.parametrize(
    "formula",
    [
        f"=SUM({GOOD_OPEN})",
        "=$A$5:INDEX($A:$A,ROWS($A:$A))",
        '=IF(A1="(","x","y")',
        "='In'!$A$5:$A$9",
        f"=SUMIF({GOOD_OPEN},$A$5:INDEX($A:$A,ROWS($A:$A)),{GOOD_OPEN})",
        f"=MAP({GOOD_OPEN},LAMBDA(k,SUMIFS({GOOD_OPEN},{GOOD_OPEN},k)))",
        "plain text, not a formula (",
    ],
)
def test_the_builder_forms_pass(formula: str) -> None:
    assert lint(book(formula)) == []


@pytest.mark.parametrize(
    ("formula", "detail"),
    [
        ("=SUM(A1", "1 '(' not closed"),
        ("=SUM(A1))", "a ')' closes nothing"),
        ('=IF(A1="x,1,2)', "a string is not closed"),
    ],
)
def test_balance(formula: str, detail: str) -> None:
    assert lint(book(formula)) == [Problem("balance", "Calc", "A1", detail)]


def test_sheet_missing() -> None:
    problems = lint(book("='Nope'!$A$1"))
    assert [(p.rule, p.cell) for p in problems] == [("sheet", "A1")]
    assert "'Nope'!" in problems[0].detail


def test_a_quote_in_a_sheet_name_is_read_doubled() -> None:
    wb = book("='O''Neil'!$A$1")
    wb.create_sheet("O'Neil")
    assert lint(wb) == []


def test_one_sheet_names_sheet_and_cell_when_index_half_has_no_prefix() -> None:
    """The bug found in #4: the INDEX half lands on the formula's own sheet."""
    problems = lint(book("=SUM('In'!$D$5:INDEX($D:$D,ROWS($D:$D)))"))
    assert {(p.rule, p.sheet, p.cell) for p in problems} == {("one-sheet", "Calc", "A1")}
    assert "$D:$D is not on In" in problems[0].detail


def test_one_sheet_when_only_the_index_half_names_a_sheet() -> None:
    assert "one-sheet" in rules(book("=SUM($D$5:INDEX('In'!$D:$D,ROWS('In'!$D:$D)))"))


def test_one_sheet_reads_a_bare_sheet_name() -> None:
    assert "one-sheet" in rules(book("=SUM(In!$D$5:INDEX($D:$D,ROWS($D:$D)))"))
    assert lint(book("=SUM('In'!$D$5:INDEX(In!$D:$D,ROWS(In!$D:$D)))")) == []


@pytest.mark.parametrize(
    ("formula", "found"),
    [
        ('=FILTER($A$17:$A,$A$17:$A<>"")', "$A$17:$A"),
        ("=SUM('In'!$A$17:$A)", "$A$17:$A"),
        ("=SUM(A5:A)", "A5:A"),
        ("=SUM(AB5:AB)", "AB5:AB"),
    ],
)
def test_open_range_a_range_with_no_last_row(formula: str, found: str) -> None:
    """#259: Google Sheets reads `A17:A` to the sheet's end, but an xlsx holding it does not
    import: the cell shows `#ERROR!` (Formula parse error). `refs.down()` writes the end."""
    problems = lint(book(formula))
    assert {(p.rule, p.cell) for p in problems} == {("open-range", "A1")}
    assert found in problems[0].detail


@pytest.mark.parametrize(
    "formula",
    ["=SUM($A$5:$A$9)", "=SUM($A:$A)", "=SUM(A5:B9)", '=IF(A1="A5:A",1,2)', f"=SUM({GOOD_OPEN})"],
)
def test_open_range_passes_closed_ranges_and_whole_columns(formula: str) -> None:
    assert lint(book(formula)) == []


def test_sheet_missing_with_a_bare_name() -> None:
    assert rules(book("=SUM(Nope!$A$1)")) == ["sheet"]


def test_one_sheet_ignores_a_reference_inside_a_string() -> None:
    assert lint(book("=SUM('In'!$D$5:INDEX('In'!$D:$D,MATCH(\"A1\",'In'!$D:$D,0)))")) == []


def test_height_when_paired_ranges_come_from_sheets_of_different_heights() -> None:
    formula = f'=SUMIFS({GOOD_OPEN},$B$5:INDEX($B:$B,ROWS($B:$B)),"x")'
    problems = lint(book(formula, rows={"In": 1005}))
    assert [(p.rule, p.sheet, p.cell) for p in problems] == [("height", "Calc", "A1")]
    assert "['Calc', 'In']" in problems[0].detail


def test_height_passes_for_equal_heights_and_for_criteria() -> None:
    same = f'=SUMIFS({GOOD_OPEN},$B$5:INDEX($B:$B,ROWS($B:$B)),"x")'
    assert lint(book(same)) == []
    criterion = f"=SUMIF({GOOD_OPEN},$B$5:INDEX($B:$B,ROWS($B:$B)),{GOOD_OPEN})"
    assert lint(book(criterion, rows={"In": 1005})) == []


def test_height_in_countifs_pairs_its_ranges_not_its_criteria() -> None:
    calc = "$B$5:INDEX($B:$B,ROWS($B:$B))"
    pair = f'=COUNTIFS({GOOD_OPEN},"x",{calc},"y")'
    assert rules(book(pair, rows={"In": 1005})) == ["height"]
    criterion = f"=COUNTIFS({GOOD_OPEN},{calc})"
    assert lint(book(criterion, rows={"In": 1005})) == []


def test_height_counts_a_sheet_shorter_than_1000_rows_as_1000() -> None:
    formula = f'=SUMIFS({GOOD_OPEN},$B$5:INDEX($B:$B,ROWS($B:$B)),"x")'
    assert lint(book(formula, rows={"In": 500, "Calc": 20})) == []
    assert lint(book(formula, rows={"In": 1000})) == []
    assert rules(book(formula, rows={"In": 1001})) == ["height"]


def test_height_in_map_arrays() -> None:
    formula = f"=MAP({GOOD_OPEN},$B$5:INDEX($B:$B,ROWS($B:$B)),LAMBDA(a,b,a+b))"
    assert rules(book(formula, rows={"Calc": 1200})) == ["height"]


@pytest.mark.parametrize(
    "formula",
    [
        '=IF((($E$5="split")>0)*($G$5<>"")>0,"x","")',  # the bug #124 brought in
        '=IF(($E$5="split")>0,"x","")',
        "=IF(ISNUMBER($A$5)=0,1,2)",
        '=IF(AND($A$5>1,$B$5<>"")<>0,1,2)',
        '=IF(0<($E$5="split"),"x","")',
        '=IF((($E$5="buy")+($E$5="sell")>0)>0,"x","")',  # #269: a sum inside the brackets
        '=IF(0<(($E$5="buy")+($E$5="sell")>0),"x","")',
        "=IF(0=ISNUMBER($A$5),1,2)",  # #426: the function after the number, with no bracket
        "=IF((ISNUMBER($A$5))>0,1,2)",  # #426: a logical function inside brackets
        "=IF(1<>(ISNUMBER($A$5)),1,2)",
    ],
)
def test_a_true_or_false_compared_with_a_number(formula: str) -> None:
    """In Google Sheets a TRUE or FALSE is greater than every number, so `FALSE>0` is TRUE:
    a test must be a number (added, multiplied, or `0+`) before it meets one."""
    assert rules(book(formula)) == ["bool-number"]


@pytest.mark.parametrize(
    "formula",
    [
        '=IF((0+($E$5="split")>0)*($G$5<>"")>0,"x","")',
        '=IF((($E$5="buy")+($E$5="sell")>0)*($G$5<>"")>0,"x","")',
        "=IF(($A$5)>0,1,2)",
        "=IF(SUM($A$5:$A$9)>0,1,2)",
        "=IF(($A$5-$B$5)>0,1,2)",
        '=IF(COUNTIF($A$5:$A$9,"<-0.001")>0,1,2)',
        "=IF(0<SUM($A$5:$A$9),1,2)",
        "=IF(0=(SUM($A$5)),1,2)",
    ],
)
def test_a_number_compared_with_a_number_passes(formula: str) -> None:
    assert lint(book(formula)) == []


def test_an_array_literal_is_one_argument() -> None:
    """`{A1,B1,C1}` is one argument of the LET, not three: B1 is not taken for a name (#426)."""
    assert lint(book("=LET(x,{A1,B1,C1},SUM(x))")) == []
    assert lint(book("=LET(x,{1,2;3,4},SUM(x))")) == []


def test_a_conditional_format_is_read_for_a_true_or_false_compared_with_a_number() -> None:
    wb = book("=1")
    wb["Calc"].conditional_formatting.add(
        "B1:B9",
        FormulaRule(formula=['($E1="split")>0']),  # type: ignore[no-untyped-call]
    )
    assert [(p.rule, p.cell) for p in lint(wb)] == [("bool-number", "B1:B9")]


@pytest.mark.parametrize(
    ("formula", "named"),
    [
        ("=LET(n2,COUNTIF(A:A,1),n2+1)", "n2"),  # #148 in Google Sheets: #NAME?
        ("=LET(a,1,AB12,2,a+AB12)", "AB12"),
        ("=MAP(A1:A3,LAMBDA(q,x1,q))", "x1"),
        ("=MAP(A1:A3,LAMBDA(q,LET(t,q,r2,t,r2)))", "r2"),
    ],
)
def test_a_let_or_lambda_name_shaped_like_a_cell(formula: str, named: str) -> None:
    """Google Sheets reads such a name as the cell and refuses the LET (`#NAME?`)."""
    found = lint(book(formula))
    assert [p.rule for p in found] == ["name"]
    assert named in found[0].detail


@pytest.mark.parametrize(
    "formula",
    ["=LET(nb,1,eye,2,nb+eye)", "=MAP(A1:A3,LAMBDA(q,r,q+r))", "=LET(x,A2,x)"],
)
def test_a_let_or_lambda_name_not_shaped_like_a_cell_passes(formula: str) -> None:
    assert lint(book(formula)) == []


def test_problem_reads_as_one_line() -> None:
    assert str(Problem("sheet", "Calc", "A1", "x")) == "sheet: Calc!A1: x"
