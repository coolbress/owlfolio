"""A sheet's content as canonical lines and a digest, to compare two builds.

What is compared is what the ticket requires to stay identical: every cell's
value or formula, the data validations, the conditional-formatting rules and
their formulas, and the workbook's sheet names, order and visibility. Styles,
widths and row heights are not compared.

`python -m owlfolio.sheet.digest OLD.xlsx NEW.xlsx` prints, per sheet, whether
the two match, and the first differing lines when they do not.
"""

from __future__ import annotations

import difflib
import hashlib
import sys
from collections.abc import Iterator
from datetime import date, datetime, time

from openpyxl import Workbook, load_workbook
from openpyxl.cell import Cell, MergedCell
from openpyxl.worksheet.worksheet import Worksheet


def cells(ws: Worksheet) -> Iterator[Cell | MergedCell]:
    """The cells that exist in the sheet (one with a value or a style does), row by row.

    `ws.iter_rows()` gives every cell of the block they span and makes, for good, the ones
    that were not there: hundreds of thousands on a hidden sheet that leaves thousands of
    rows for its formulas to fill (#50).
    """
    for at in sorted(ws._cells):
        yield ws._cells[at]


def _value(v: object) -> str:
    if isinstance(v, datetime | date | time):
        return f"{type(v).__name__}:{v.isoformat()}"
    if not isinstance(v, str | int | float | bool):
        msg = f"no stable text for a {type(v).__name__} cell value"
        raise TypeError(msg)
    return f"{type(v).__name__}:{v!r}"


def lines(ws: Worksheet, before_row: int | None = None) -> list[str]:
    """The sheet's compared content, one fact per line, in a fixed order.

    With `before_row`, only the cells above that row count (validations and
    conditional formats still all do): for a sheet ported in part.
    """
    out = [
        f"cell {c.coordinate} {_value(c.value)}"
        for c in cells(ws)
        if c.value is not None and (before_row is None or c.row < before_row)
    ]
    for dv in ws.data_validations.dataValidation:
        out.append(
            f"validation {dv.sqref} {dv.type} {dv.operator} {dv.formula1!r} {dv.formula2!r} "
            f"blank={dv.allow_blank} error={dv.showErrorMessage} {dv.errorTitle!r} {dv.error!r} "
            f"style={dv.errorStyle} hide-dropdown={dv.showDropDown} "
            f"prompt={dv.showInputMessage} {dv.promptTitle!r} {dv.prompt!r}"
        )
    for cf in ws.conditional_formatting:
        for rule in cf.rules:
            out.append(f"format {cf.sqref} {rule.type} {rule.operator} {rule.formula!r}")
    return out


def digest(ws: Worksheet, before_row: int | None = None) -> str:
    """sha256 of the sheet's lines (above `before_row`, when given)."""
    return hashlib.sha256("\n".join(lines(ws, before_row)).encode()).hexdigest()


def sheets(wb: Workbook) -> list[str]:
    """The workbook's sheets in order, each as `name state`."""
    return [f"{ws.title} {ws.sheet_state}" for ws in wb.worksheets]


def compare(old: Workbook, new: Workbook, context: int = 3) -> list[str]:
    """A report line per sheet, with a short diff under each that differs."""
    report = [f"sheets: {'same' if sheets(old) == sheets(new) else 'DIFFERENT'}"]
    if sheets(old) != sheets(new):
        report += [f"  old {s}" for s in sheets(old)] + [f"  new {s}" for s in sheets(new)]
    for ws in old.worksheets:
        if ws.title not in new.sheetnames:
            report.append(f"{ws.title}: missing in new")
            continue
        a, b = lines(ws), lines(new[ws.title])
        if a == b:
            report.append(f"{ws.title}: same ({len(a)} lines, {digest(ws)[:12]})")
            continue
        report.append(f"{ws.title}: DIFFERENT")
        diff = difflib.unified_diff(a, b, "old", "new", n=context, lineterm="")
        report += ["  " + d for d in list(diff)[:40]]
    return report


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 2:
        print("usage: python -m owlfolio.sheet.digest OLD.xlsx NEW.xlsx", file=sys.stderr)
        return 2
    report = compare(load_workbook(args[0]), load_workbook(args[1]))
    print("\n".join(report))
    return 0 if all("DIFFERENT" not in r and "missing" not in r for r in report) else 1


if __name__ == "__main__":
    raise SystemExit(main())
