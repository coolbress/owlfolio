"""The terminal-style building blocks the visible sheets share.

A title bar, section rules, table headings, KPI cards and in-cell charts. One
`Ui` per worksheet; the sheets that use it look alike because they draw with
the same pieces.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, TypedDict, Unpack

from openpyxl.cell.cell import Cell, MergedCell
from openpyxl.styles import Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

if TYPE_CHECKING:
    from openpyxl.cell import _CellSetValue

from ..money import shown
from . import layout
from .style import ACCENT, BG, MUTED, PANEL, TEXT, UNDER, aligned, fill, font, updown

NO_BORDER = Border()


class Look(TypedDict, total=False):
    """The keyword arguments of `Ui.cell` that style a cell."""

    size: float
    color: str
    bold: bool
    bg: str
    align: str | None
    border: Border
    wrap: bool | None


class Styled(Look, total=False):
    """`Look`, with the value and format a cell is given as well."""

    value: _CellSetValue
    fmt: str | None


class Ui:
    def __init__(self, ws: Worksheet, *, wrap: bool | None = False) -> None:
        """`wrap` is every cell's text-wrap setting unless a call gives one; the dashboard
        leaves it unset (None), as the old builder's dashboard did."""
        self.ws = ws
        self.wrap = wrap

    def cell(
        self,
        ref: str,
        value: _CellSetValue = None,
        fmt: str | None = None,
        size: float = 10,
        color: str = TEXT,
        *,
        bold: bool = False,
        bg: str = BG,
        align: str | None = None,
        border: Border = NO_BORDER,
        wrap: bool | None = None,
    ) -> Cell | MergedCell:
        c = self.ws[ref]
        if not isinstance(c, Cell | MergedCell):
            msg = f"{self.ws.title}!{ref} is not one cell"
            raise TypeError(msg)
        if value is not None:  # a merged cell other than the first takes style only
            c.value = value
        c.font = font(size=size, color=color, bold=bold)
        c.fill = fill(bg)
        c.border = border
        if fmt:
            c.number_format = shown(fmt)
        wrap = self.wrap if wrap is None else wrap
        c.alignment = aligned(align, wrap)
        return c

    def td(
        self, ref: str, value: _CellSetValue = None, fmt: str | None = None, **kw: Unpack[Look]
    ) -> Cell | MergedCell:
        """A table cell: `cell` with a line under it."""
        kw.setdefault("border", UNDER)
        return self.cell(ref, value, fmt, **kw)

    def span(self, rng: str, **kw: Unpack[Styled]) -> Cell | MergedCell:
        """Merge `rng`, give every cell the background and border, style the first."""
        self.ws.merge_cells(rng)
        a, b = rng.split(":")
        first, last = self.ws[a], self.ws[b]
        bg, border = kw.get("bg", BG), kw.get("border", NO_BORDER)
        for col in range(first.column, last.column + 1):
            for row in range(first.row, last.row + 1):
                self.cell(f"{get_column_letter(col)}{row}", bg=bg, border=border)
        return self.cell(a, **kw)

    def _columns(self, c1: str, c2: str) -> range:
        return range(self.ws[f"{c1}1"].column, self.ws[f"{c2}1"].column + 1)

    def bar(self, text: str, right: str, c1: str = "B", c2: str = "N") -> None:
        """The orange title bar across row 1."""
        for col in self._columns(c1, c2):
            self.cell(f"{get_column_letter(col)}1", bg=ACCENT)
        self.cell(f"{c1}1", text, size=11, color="000000", bold=True, bg=ACCENT)
        self.cell(f"{c2}1", right, size=9, color="000000", bold=True, bg=ACCENT, align="right")
        self.ws.row_dimensions[1].height = 24
        self.ws.row_dimensions[2].height = 8

    def section(self, row: int, text: str, c1: str = "B", c2: str = "N") -> None:
        line = Border(bottom=Side(style="thin", color=ACCENT))
        for col in self._columns(c1, c2):
            self.cell(f"{get_column_letter(col)}{row}", border=line)
        self.cell(f"{c1}{row}", text, color=ACCENT, bold=True, border=line)
        self.ws.row_dimensions[row].height = 22

    def head(self, row: int, labels: Sequence[tuple[str, str]]) -> None:
        """Table headings; a ref like "F:H" spans those columns."""
        for ref, text in labels:
            a = ref.split(":")[0]
            if ":" in ref:
                self.span(f"{a}{row}:{ref.split(':')[1]}{row}", bg=PANEL, border=UNDER)
            self.cell(f"{a}{row}", text, size=9, color=MUTED, bold=True, bg=PANEL,
                      align="center", border=UNDER, wrap=True)  # fmt: skip
        self.ws.row_dimensions[row].height = 30

    def kpi(
        self,
        c1: str,
        c2: str,
        label: str,
        formula: _CellSetValue,
        fmt: str | None,
        sub: str,
        subfmt: str | None = None,
        color: str = TEXT,
        *,
        colored: bool = False,
        size: float = 15,
    ) -> None:
        """A card in rows 3 to 5: label, value, a line under it."""
        top = Border(top=Side(style="thin", color=ACCENT))
        rows: list[Styled] = [
            {"value": label, "size": 9, "color": MUTED, "bold": True, "bg": PANEL, "border": top},
            {"value": formula, "fmt": fmt, "size": size, "color": color, "bold": True,
             "bg": PANEL, "align": "left"},
            {"value": sub, "fmt": subfmt, "size": 9, "color": MUTED, "bg": PANEL, "align": "left"},
        ]  # fmt: skip
        for r, style in zip((3, 4, 5), rows, strict=True):
            if c1 != c2:
                self.span(f"{c1}{r}:{c2}{r}", **style)
            else:
                self.cell(f"{c1}{r}", **style)
        if colored:
            updown(self.ws, f"{c1}4")
        for r, height in ((3, 22), (4, 36), (5, 20), (6, 10)):
            self.ws.row_dimensions[r].height = height

    @staticmethod
    def spark(value: str, option: str) -> str:
        """An in-cell chart of `value` with one of the lists sheet's option blocks."""
        return f'=IFERROR(SPARKLINE({value},{layout.SPARK[option].ref()}),"")'
