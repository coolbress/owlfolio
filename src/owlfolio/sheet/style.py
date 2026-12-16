"""The template's look: palette, fonts, number formats and cell-style helpers.

Every sheet module styles its cells through these helpers, so a colour or a
format changes here once. Styles are set per cell, as the old builder did:
the xlsx then carries no named styles, and Google Sheets imports it the same.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from functools import cache
from typing import TYPE_CHECKING, Literal

from openpyxl import Workbook
from openpyxl.cell.cell import Cell
from openpyxl.formatting.rule import CellIsRule, ColorScaleRule, FormulaRule, Rule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.utils.indexed_list import IndexedList
from openpyxl.worksheet.dimensions import ColumnDimension
from openpyxl.worksheet.worksheet import Worksheet

from ..money import RATE_MARK, shown
from .refs import Later, arr

if TYPE_CHECKING:
    from openpyxl.cell import _CellSetValue

FONT = "Roboto Mono"
BG = "0B0B0C"  # background: the brand's Night (brand/BRAND.md)
PANEL = "16161A"  # calculated cells, cards: the brand's Panel (brand/BRAND.md)
HEAD = "161616"  # table headers
LINE = "2A2A2A"
TEXT = "EDEDED"
MUTED = "8C8C8C"
ACCENT = "FFA028"
INPUT_BG = "0B1B2E"
INPUT_FG = "7CC4FF"
#: The brand's Up and Down (brand/BRAND.md), the US way. They mark data only.
UP = "22C55E"  # a rise is green
DOWN = "EF4444"  # a fall is red
ALERT = "FF6B6B"  # warning text: a red of its own, because it is not a fall
BAND = "3B3B45"  # the dashboard's section band (#498)
PICK = "FFE0B0"  # a drop-down on a section band (#498)
WARN = "8E1B16"
#: A rebalance buy or sell: both mark a row to act on. The word and the amount's sign
#: tell them apart; red stays for falls and warnings.
TRADE_CALL = ACCENT
#: A trade cell by what its row's type does with it (#47, decided 2026-12-05): needed and
#: empty, needed and filled (also the date, account and type, which every row needs),
#: optional, and unused with a value typed in it. An unused empty cell has the ground's
#: colour. Needed and optional were two navies no one could tell apart; #289 (decided
#: 2026-12-10, from candidate samples seen in Google Sheets) made them these.
NEED_BG = "4A3600"
NEEDED_BG = "1E4470"
OPTIONAL_BG = "132132"
WRONG_BG = "4A1414"
GOOD = "4AF6C3"  # a signal that is fine
TILE, TILE_SUB = "101010", "BDBDBD"  # the dashboard's map tiles and their small text


def _shade(color: str, share: float) -> str:
    """`color` darkened toward black, `share` of each channel kept."""
    return "".join(f"{round(int(color[i : i + 2], 16) * share):02X}" for i in (0, 2, 4))


#: Map tile fills by today's change: up 2% or more, up, down 2% or more, down.
TILE_UP_BIG, TILE_UP = _shade(UP, 0.6), _shade(UP, 0.3)
TILE_DOWN_BIG, TILE_DOWN = _shade(DOWN, 0.6), _shade(DOWN, 0.3)
HEAT_LOW, HEAT_HIGH = PANEL, "B36B00"  # the dividends heat map, from nothing to the most

#: Money in the base. Every whole amount in a format is shown with the base's decimals
#: where the format is written (`money.shown`).
F_KRW = '#,##0;-#,##0;"-"'
#: An amount in the base inside a sentence: `TEXT(x,"{AMOUNT}")`.
AMOUNT = Later(lambda: shown("#,##0"))
F_LOCAL = '#,##0.00;-#,##0.00;"-"'
F_QTY = "General"
F_PCT = '0.0%;-0.0%;"-"'
#: A rate into the base: two decimals, or more below 1 where that can happen (`money.shown`).
F_FX = RATE_MARK + '#,##0.00;-#,##0.00;"-"'
#: The same with no sign or zero sections, where the currency view shows a rate.
F_RATE = RATE_MARK + "#,##0.00"
#: A typed price, or a price shown from one: the same rule as a rate, since an exchange
#: row's price is its rate (#95) and a share can cost less than 1.
F_PRICE = F_FX
#: The input sheet's Amount: money or a price, and on a spin-off or demerger a ratio (#75),
#: which must read as typed. Two decimals always, up to eight when typed. One format for the
#: column, in every base: Google Sheets' conditional formats set no number format.
F_AMOUNT = '#,##0.00######;-#,##0.00######;"-"'

_THIN = Side(style="thin", color=LINE)
BOX = Border(left=_THIN, right=_THIN, top=_THIN, bottom=_THIN)
UNDER = Border(bottom=_THIN)

Kind = Literal["calc", "input", "plain", "help"]
_FILL: dict[Kind, str] = {"calc": PANEL, "input": INPUT_BG, "plain": BG, "help": BG}
_COLOR: dict[Kind, str] = {"calc": TEXT, "input": INPUT_FG, "plain": TEXT, "help": MUTED}


#: Fonts, fills and alignments are made once per set of arguments and shared by
#: every cell that uses them (a build sets tens of thousands). Never change one in place.
@cache
def font(*, size: float = 10, color: str = TEXT, bold: bool = False) -> Font:
    return Font(name=FONT, size=size, color=color, bold=bold)


@cache
def fill(color: str) -> PatternFill:
    return PatternFill("solid", start_color=color, end_color=color)


@cache
def aligned(horizontal: str | None, wrap: bool | None = None) -> Alignment:
    """Aligned `horizontal`, centred vertically, wrapped as `wrap` says (unset when None)."""
    return Alignment(horizontal=horizontal, vertical="center", wrap_text=wrap)


class _Remembering[T](IndexedList[T]):
    """A workbook's list of one kind of style that knows the objects it was given.

    Setting a cell's style looks it up in this list, and openpyxl hashes the
    style object again, field by field, on every lookup: most of a build's time.
    An object given before is found by identity instead. Any other goes through
    openpyxl's own lookup, so every index, and the saved file, is the same.
    """

    def __init__(self, items: IndexedList[T]) -> None:
        super().__init__(items)
        self._seen: dict[int, tuple[T, int]] = {}  # the object is kept, so its id stays its own

    def add(self, value: T) -> int:
        seen = self._seen.get(id(value))
        if seen is not None and seen[0] is value:
            return seen[1]
        index = super().add(value)
        self._seen[id(value)] = (value, index)
        return index


#: The workbook's style lists a cell's style is looked up in (openpyxl's own names).
STYLE_LISTS = ("_fonts", "_fills", "_borders", "_alignments", "_protections")


def remember_styles(wb: Workbook) -> None:
    """Make setting a style on `wb`'s cells fast; what `wb` saves is unchanged."""
    for name in STYLE_LISTS:
        setattr(wb, name, _Remembering(getattr(wb, name)))


def warn_font() -> Font:
    """The bold white text over `WARN` that flags a cell needing attention."""
    return Font(color="FFFFFF", bold=True)


def paint(ws: Worksheet, rows: int, cols: int) -> None:
    """Hide the grid and give the top-left `rows` x `cols` block the dark base."""
    ws.sheet_view.showGridLines = False
    base_font, base_fill = font(), fill(BG)
    for row in ws.iter_rows(min_row=1, max_row=rows, min_col=1, max_col=cols):
        for c in row:
            c.fill = base_fill
            c.font = base_font


def trim_right(ws: Worksheet, last_col: int, last_row: int) -> None:
    """Two wide dark columns right of `last_col` down to `last_row`, the rest hidden.

    For a sheet that grows downward: the rows below stay open.
    """
    ws.sheet_view.showGridLines = False
    for margin in (last_col + 1, last_col + 2):
        ws.column_dimensions[get_column_letter(margin)].width = 255
        for r in range(1, last_row + 1):
            ws.cell(r, margin).fill = fill(BG)
    rest = get_column_letter(last_col + 3)
    ws.column_dimensions[rest] = ColumnDimension(ws, index=rest, min=last_col + 3, max=16384,
                                                 hidden=True)  # fmt: skip


def header(ws: Worksheet, row: int, col: int, labels: Sequence[str], height: float = 30) -> None:
    """A table header row starting at column number `col`."""
    for i, text in enumerate(labels):
        c = ws.cell(row, col + i, text)
        c.font = font(bold=True, color=ACCENT)
        c.fill = fill(HEAD)
        c.alignment = aligned("center", wrap=True)
        c.border = BOX
    ws.row_dimensions[row].height = height


def title(ws: Worksheet, text: str, sub: str | None = None) -> None:
    """The sheet's title in A1 and, when given, a line under it in A2."""
    ws["A1"].value = text
    ws["A1"].font = font(size=16, bold=True, color=ACCENT)
    ws.row_dimensions[1].height = 30
    if sub:
        ws["A2"].value = sub
        ws["A2"].font = font(color=MUTED)


def note(ws: Worksheet, cell: str, text: str, color: str = MUTED, *, bold: bool = True) -> None:
    ws[cell].value = text
    ws[cell].font = font(bold=bold, color=color)


def put(
    ws: Worksheet,
    cell: str,
    value: _CellSetValue = None,
    fmt: str | None = None,
    kind: Kind = "calc",
    align: str | None = None,
    *,
    bold: bool = False,
    color: str | None = None,
    border: Border = BOX,
) -> Cell:
    """Style one cell as `kind` and, unless `value` is None, set its value."""
    c = ws[cell]
    if not isinstance(c, Cell):
        msg = f"{ws.title}!{cell} is not one writable cell"
        raise TypeError(msg)
    if value is not None:
        c.value = value
    c.fill = fill(_FILL[kind])
    c.font = font(bold=bold, color=color or _COLOR[kind])
    c.border = border
    if fmt:
        c.number_format = shown(fmt)
    if align:
        c.alignment = aligned(align)
    return c


def column_format(ws: Worksheet, col: str, fmt: str) -> None:
    """The number format of the column's cells with no style of their own: an array formula
    fills them, and the format of its first cell does not reach them (days showed as 46018)."""
    ws.column_dimensions[col].number_format = shown(fmt)


def put_arr(ws: Worksheet, cell: str, body: str, fmt: str | None = None) -> Cell:
    """A calculation sheet's column: one array formula in its first data cell."""
    return put(ws, cell, arr(body), fmt, kind="help")


def heads(ws: Worksheet, labels: Mapping[str, str], row: int = 4) -> None:
    """Column headings of a calculation sheet, keyed by column letter."""
    for col, text in labels.items():
        c = put(ws, f"{col}{row}", text, kind="help", bold=True)
        c.alignment = aligned("center", wrap=True)
        ws.column_dimensions[col].width = 14
    ws.row_dimensions[row].height = 44


def cell_is(
    operator: str, formula: str, font: Font | None = None, fill: PatternFill | None = None
) -> Rule:
    """A conditional format that compares the cell with `formula`."""
    rule: Rule = CellIsRule(operator=operator, formula=[formula], font=font, fill=fill)  # type: ignore[no-untyped-call]
    return rule


def heat() -> Rule:
    """A two-colour scale from 0 (`HEAT_LOW`) to the range's largest value (`HEAT_HIGH`)."""
    rule: Rule = ColorScaleRule(start_type="num", start_value=0, start_color=HEAT_LOW,  # type: ignore[no-untyped-call]
                                end_type="max", end_color=HEAT_HIGH)  # fmt: skip
    return rule


def when(formula: str, font: Font | None = None, fill: PatternFill | None = None) -> Rule:
    """A conditional format that applies where `formula` is true."""
    rule: Rule = FormulaRule(formula=[formula], font=font, fill=fill)  # type: ignore[no-untyped-call]
    return rule


def updown(ws: Worksheet, rng: str) -> None:
    """`UP` above zero, `DOWN` below."""
    for op, color in (("greaterThan", UP), ("lessThan", DOWN)):
        ws.conditional_formatting.add(rng, cell_is(op, "0", Font(color=color)))


def changed(values: Sequence[float], by_letter: Mapping[str, float]) -> tuple[float, ...]:
    """Column widths from column A on, some of them changed by column letter."""
    return tuple(by_letter.get(get_column_letter(i), w) for i, w in enumerate(values, start=1))


def widths(ws: Worksheet, values: Sequence[float]) -> None:
    """Column widths from column A on."""
    for i, w in enumerate(values, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
