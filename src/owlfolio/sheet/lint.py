"""Checks run over a built workbook's formulas, before anyone imports it.

Each rule catches a mistake that Google Sheets reports only after import, as
an error in a cell somebody may never open:

- `balance`: parentheses and double quotes pair up.
- `sheet`: every `'name'!` prefix names a sheet in the workbook.
- `one-sheet`: an open-ended range `X!$A$5:INDEX(...)` names the same sheet
  inside INDEX as before the colon. Google Sheets reads an unprefixed half on
  the formula's own sheet and refuses the range (found in #4).
- `height`: the open-ended ranges one SUMIFS, COUNTIFS, SUMIF or MAP pairs
  up (its ranges, not its criteria) come from one sheet, or from sheets of
  equal height. Ranges that run to the end of sheets of different heights
  differ in size, and the function fails. A sheet's height is taken as the
  rows Google Sheets gives it on import: its used rows, at least 1,000.
- `bool-number`: no TRUE or FALSE is compared with a number. In Google Sheets
  one is greater than every number, so `(A="x")>0` is TRUE even where A is
  not "x" (#124's check message, a type unused by one type alone). A test
  becomes a number when added, multiplied or written `0+(...)`. Read in
  conditional formats too.
- `name`: no LET or LAMBDA name is shaped like a cell (`n2`, `AB12`, any case).
  Google Sheets reads it as the cell and refuses the formula with `#NAME?`
  (found in #148's trial build).
- `open-range`: no range runs from a cell to a bare column (`$A$17:$A`). Google
  Sheets reads one to the sheet's end, but an xlsx holding it does not import:
  the cell shows `#ERROR!` (Formula parse error; found in #259's upload).
  `refs.down()` writes the end with INDEX instead.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass

from openpyxl import Workbook
from openpyxl.worksheet.worksheet import Worksheet

from .digest import cells

#: Rows Google Sheets gives an imported sheet when fewer are used.
IMPORT_MIN_ROWS = 1000

# A sheet prefix, quoted ('거래 계산'!) or bare (In!), starting at no word or reference.
_PREFIX = r"(?:'(?:[^']|'')+'|[^\W\d][\w.]*)!"
_START = r"(?<![\w.!'$])"
_PREFIX_AT = re.compile(rf"{_START}({_PREFIX})")
_REF = re.compile(
    rf"{_START}({_PREFIX})?"
    r"(\$?[A-Z]{1,3}\$?\d+(?::\$?[A-Z]{1,3}\$?\d+)?|\$?[A-Z]{1,3}:\$?[A-Z]{1,3})"
    r"(?![\w(])"
)
_OPEN = re.compile(rf"{_START}({_PREFIX})?\$?[A-Z]{{1,3}}\$?\d+:INDEX\(")
#: A cell, then a colon, then a column with no row: `A5:A`, `$A$17:$A`.
_OPEN_END = re.compile(r"(?<![\w.$])\$?[A-Z]{1,3}\$?\d+:\$?[A-Z]{1,3}(?![\w$(!])")
_PAIRS = ("SUMIFS", "COUNTIFS", "SUMIF", "MAP")
#: A comparison operator, not part of a longer one.
_CMP = r"(?:<>|>=|<=|=|<|>)"
_NUMBER = r"-?\d+(?:\.\d+)?"
_NUMBER_AFTER = re.compile(rf"(?<![<>=]){_CMP}\s*{_NUMBER}(?![\w.])")
_NUMBER_BEFORE = re.compile(rf"(?<![\w.$]){_NUMBER}\s*{_CMP}(?![<>=])\s*(?=[A-Za-z(])")
#: Functions that give TRUE or FALSE.
_LOGICAL = re.compile(
    r"AND|OR|NOT|XOR|EXACT|REGEXMATCH|ISBLANK|ISERR|ISERROR|ISNA|ISNUMBER|ISTEXT|ISLOGICAL"
    r"|ISNONTEXT|ISREF|ISEVEN|ISODD|ISFORMULA|ISDATE|ISEMAIL|ISURL|ISBETWEEN"
)  # not ISOWEEKNUM, a number
_TOP_CMP = re.compile(_CMP)
_NAMERS = re.compile(r"(?<![A-Za-z0-9_.])(LET|LAMBDA)\(")
_CELL_SHAPED = re.compile(r"[A-Za-z]{1,3}\d+")
_ARITHMETIC = set("+-*/&^")


def _ranges(name: str, args: list[str]) -> list[str]:
    """The arguments that must be the same size; a criterion may differ."""
    if name == "SUMIF":
        return args[0:1] + args[2:3]
    if name == "SUMIFS":
        return args[0:1] + args[1::2]
    if name == "COUNTIFS":
        return args[0::2]
    return [a for a in args if not a.strip().startswith("LAMBDA(")]  # MAP


@dataclass(frozen=True)
class Problem:
    rule: str
    sheet: str
    cell: str
    detail: str

    def __str__(self) -> str:
        return f"{self.rule}: {self.sheet}!{self.cell}: {self.detail}"


def _unquote(prefix: str | None, own: str) -> str:
    """The sheet a prefix names; no prefix is the formula's own sheet."""
    if not prefix:
        return own
    return prefix[1:-2].replace("''", "'") if prefix.startswith("'") else prefix[:-1]


def _blank_strings(formula: str) -> str:
    """The formula with the inside of each string literal blanked to spaces."""
    out, inside = [], False
    for ch in formula:
        if ch == '"':
            inside = not inside
            out.append(ch)
        else:
            out.append(" " if inside else ch)
    return "".join(out)


def _close(text: str, start: int) -> int:
    """Index of the parenthesis closing the one just before `start`."""
    depth = 1
    for i in range(start, len(text)):
        depth += {"(": 1, ")": -1}.get(text[i], 0)
        if depth == 0:
            return i
    return len(text)


def _args(text: str, start: int) -> list[str]:
    """The top-level arguments of the call whose `(` is just before `start`. An array literal
    `{...}` is inside one argument, as a bracket is (#426)."""
    end, args, depth, mark = _close(text, start), [], 0, start
    for i in range(start, end):
        depth += {"(": 1, ")": -1, "{": 1, "}": -1}.get(text[i], 0)
        if text[i] == "," and depth == 0:
            args.append(text[mark:i])
            mark = i + 1
    args.append(text[mark:end])
    return args


def _balance(formula: str) -> str | None:
    depth, inside = 0, False
    for ch in formula:
        if ch == '"':
            inside = not inside
        elif not inside:
            depth += {"(": 1, ")": -1}.get(ch, 0)
            if depth < 0:
                return "a ')' closes nothing"
    if inside:
        return "a string is not closed"
    return f"{depth} '(' not closed" if depth else None


def _open_sheet(arg: str, own: str) -> str | None:
    """The sheet of an argument that is one open-ended range, else None."""
    arg = arg.strip()
    match = _OPEN.match(arg)
    if not match or _close(arg, match.end()) != len(arg) - 1:
        return None
    return _unquote(match.group(1), own)


def _top(operand: str) -> str:
    """`operand` with everything inside brackets blanked, its own top level kept."""
    out, depth = [], 0
    for ch in operand:
        if ch == ")":
            depth -= 1
        out.append(ch if depth == 0 and ch not in "()" else " ")
        if ch == "(":
            depth += 1
    return "".join(out)


def _operand(text: str, at: int, step: int) -> str:
    """The operand that ends at `at` (`step` -1) or starts at it (`step` 1): up to a
    comma, an unmatched bracket or another comparison on the same level."""
    depth, i = 0, at
    while 0 <= i < len(text):
        ch = text[i]
        if ch in "()":
            depth += 1 if (ch == ")") == (step < 0) else -1
            if depth < 0:
                break
        elif depth == 0 and ch in ",;<>=":
            break
        i += step
    return text[i + 1 : at + 1] if step < 0 else text[at:i]


def _is_logical(operand: str) -> bool:
    """Whether `operand` gives TRUE or FALSE: one call of a logical function, or brackets
    around a comparison, with no arithmetic outside them. Arithmetic inside the brackets
    belongs to what is compared: `((a)+(b)>0)` is a TRUE or FALSE (#269)."""
    operand = operand.strip()
    flat = _top(operand)
    if _ARITHMETIC & set(flat) or not operand.endswith(")"):
        return False
    head = flat.strip()
    if not head:  # bare brackets: a comparison at their top level, or a logical call (#426)
        inside = operand[1:-1]
        return bool(_TOP_CMP.search(_top(inside))) or _is_logical(inside)
    return bool(_LOGICAL.fullmatch(head))


def _bool_numbers(text: str) -> Iterator[str]:
    """Each TRUE or FALSE that `text` compares with a number."""
    for match in _NUMBER_AFTER.finditer(text):
        if _is_logical(left := _operand(text, match.start() - 1, -1)):
            yield f"{left.strip()}{match.group(0)}"
    for match in _NUMBER_BEFORE.finditer(text):
        if _is_logical(right := _operand(text, match.end(), 1)):
            yield f"{match.group(0)}{right.strip()}"


def _names(text: str) -> Iterator[str]:
    """Each name a LET (every other argument but the last) or a LAMBDA (every argument
    but the last) gives."""
    for call in _NAMERS.finditer(text):
        args = _args(text, call.end())[:-1]
        yield from (a.strip() for a in (args[::2] if call.group(1) == "LET" else args))


def _shape_problems(text: str) -> Iterator[tuple[str, str]]:
    """Names shaped like a cell, ranges with no last row, TRUE or FALSE against a number."""
    for name in _names(text):
        if _CELL_SHAPED.fullmatch(name):
            yield "name", f"a LET or LAMBDA name is shaped like a cell: {name}"
    for match in _OPEN_END.finditer(text):
        yield "open-range", f"a range with no last row, which does not import: {match.group(0)}"
    for found in _bool_numbers(text):
        yield "bool-number", f"compares TRUE or FALSE with a number: {found}"


def _sheet_problems(text: str, own: str, heights: dict[str, int]) -> Iterator[tuple[str, str]]:
    """Sheets that do not exist, and an open-range function reaching onto two sheets."""
    for prefix in _PREFIX_AT.findall(text):
        if _unquote(prefix, own) not in heights:
            yield "sheet", f"names a missing sheet {prefix}"
    for match in _OPEN.finditer(text):
        outer = _unquote(match.group(1), own)
        inner = text[match.end() : _close(text, match.end())]
        for ref in _REF.finditer(inner):
            if _unquote(ref.group(1), own) != outer:
                yield "one-sheet", f"{match.group(0)}...: {ref.group(0)} is not on {outer}"


def _height_problems(text: str, own: str, heights: dict[str, int]) -> Iterator[tuple[str, str]]:
    """A paired function comparing open ranges on sheets of different heights."""
    for name in _PAIRS:
        for call in re.finditer(rf"(?<![A-Za-z0-9_.]){name}\(", text):
            args = _ranges(name, _args(text, call.end()))
            sheets = {s for a in args if (s := _open_sheet(a, own)) is not None}
            sized = {heights.get(s, 0) for s in sheets}
            if len(sheets) > 1 and len(sized) > 1:
                yield (
                    "height",
                    f"{name} compares open ranges on {sorted(sheets)} of heights {sized}",
                )


def _formula_problems(text: str, own: str, heights: dict[str, int]) -> Iterator[tuple[str, str]]:
    yield from _shape_problems(text)
    yield from _sheet_problems(text, own, heights)
    yield from _height_problems(text, own, heights)


def height(ws: Worksheet) -> int:
    """The rows the sheet will have once imported into Google Sheets."""
    return max(ws.max_row, IMPORT_MIN_ROWS)


def lint(wb: Workbook) -> list[Problem]:
    """Every problem in the workbook's formulas; an empty list is a pass."""
    heights = {ws.title: height(ws) for ws in wb.worksheets}
    found: list[Problem] = []
    for ws in wb.worksheets:
        for c in cells(ws):
            value = c.value
            if not (isinstance(value, str) and value.startswith("=")):
                continue
            if (why := _balance(value)) is not None:
                found.append(Problem("balance", ws.title, c.coordinate, why))
                continue
            for rule, why in _formula_problems(_blank_strings(value), ws.title, heights):
                found.append(Problem(rule, ws.title, c.coordinate, why))
        for cf in ws.conditional_formatting:
            for r in cf.rules:
                for formula in r.formula or []:
                    for why in _bool_numbers(_blank_strings(str(formula))):
                        found.append(Problem("bool-number", ws.title, str(cf.sqref), why))
    return found
