"""The guide sheet ("사용법"): how to use the template, on one sheet.

At a glance, getting started, a worked example (both in the build's base, #47 piece
12b), which cells each type takes, the question each sheet answers, what to do when
stuck, and how it calculates. The old builder's last three sections, which depended on pasting
its Apps Script (automatic recording, the phone app, the code itself), are not
ported: the app creates the sheet and reads and writes it itself.

The guide ends inside a window about 1,090 pixels wide, and a line longer than
that room wraps onto a taller row (#47 piece 12, decided 2026-12-05): in such a
window the stuck table's long answers had been cut at the right edge.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Sequence

from openpyxl.utils import column_index_from_string
from openpyxl.utils import get_column_letter as col_of

from .. import style
from ..context import Build
from ..labels import (
    GUIDE,
    GUIDE_EXAMPLE_HEADS,
    GUIDE_FIELD_HEADS,
    GUIDE_FIELD_ROWS,
    GUIDE_GLANCE,
    GUIDE_HOW,
    GUIDE_SHEETS,
    GUIDE_STUCK_HEADS,
    GUIDE_STUCK_ROWS,
    Sheet,
    guide_example_note,
    guide_examples,
    guide_start,
    kind_name,
)  # fmt: skip
from ..style import ACCENT, MUTED, TEXT, UNDER
from ..ui import Ui

LAST = "J"  # the guide's last column
#: Widths from column A; A to J sum to 137, inside the window's 138 (`test_input_filter`).
#: The example table uses B to J and the field table B to H; a table's cells wrap, and
#: each column holds its longest word with the margin of a wrapped heading.
WIDTHS = [2, 30, 12, 14, 15, 15, 14, 10, 12, 13, 2]
#: Measured in Google Sheets at 100% (2026-12-05, `tests/test_language.py`): at
#: 10 points a Latin character takes about 8.0 pixels and a Hangul syllable about 11.5
#: to 12, taken as 13 and never less (decided 2026-12-05); a unit of column width about 7.0 pixels,
#: and a cell's padding about 6.
CHAR_PX, HANGUL_PX, WIDTH_PX, PAD_PX = 8.0, 13.0, 7.0, 6.0
#: Points a line takes at 10 points, and the height of a one-line row.
LINE, ONE_LINE = 15, 18


def _pixels(text: str, size: float) -> float:
    """A text's width in pixels at `size` points."""
    return size / 10 * sum(HANGUL_PX if unicodedata.east_asian_width(ch) in "WF" else CHAR_PX
                           for ch in text)  # fmt: skip


def _lines(text: str, width: float, size: float) -> int:
    """Lines `text` takes, wrapped word by word in columns `width` wide at `size` points,
    one space kept free at the end of a line for words the estimate puts at the edge."""
    space = _pixels(" ", size)
    room, lines, used = width * WIDTH_PX - PAD_PX - space, 1, 0.0
    for word in text.split():
        w = _pixels(word, size)
        if used and used + space + w > room:
            lines, used = lines + 1, w
        else:
            used = used + space + w if used else w
    return lines


def _room_from(col: int) -> int:
    """The width from column number `col` to `LAST`."""
    return sum(WIDTHS[col - 1 : column_index_from_string(LAST)])


def _height(text: str, width: float, size: float) -> float:
    lines = _lines(text, width, size)
    return ONE_LINE if lines == 1 else lines * LINE * size / 10 + 3


class _Page:
    """Writes the guide top to bottom, one row after another."""

    def __init__(self, ui: Ui) -> None:
        self.ui, self.row = ui, 3
        self.room = _room_from(3)  # C to LAST

    def line(self, label: str, text: str, *, muted: bool = False) -> None:
        r = self.row
        self.ui.cell(f"B{r}", label, bold=True, color=ACCENT if label else TEXT)
        self.ui.span(f"C{r}:{LAST}{r}", value=text, color=MUTED if muted else TEXT, wrap=True)
        self.ui.ws.row_dimensions[r].height = _height(text, self.room, 10)
        self.row += 1

    def lines(self, items: Sequence[tuple[str, str, bool] | tuple[str, str]]) -> None:
        for item in items:
            self.line(item[0], item[1], muted=bool(item[2]) if len(item) > 2 else False)

    def title(self, text: str) -> None:
        self.row += 1
        self.ui.section(self.row, text, "B", LAST)
        self.row += 1

    def table(
        self,
        headers: Sequence[str],
        rows: Sequence[Sequence[str]],
        *,
        first_bold: bool = True,
        wide_last: bool = False,
    ) -> None:
        """A table from column B, its cells wrapped and each row as tall as its longest
        cell; with `wide_last`, the last column runs to `LAST`."""
        r, n = self.row, len(headers)
        last_ref = f"{col_of(1 + n)}:{LAST}" if wide_last else col_of(1 + n)
        heads = [(col_of(2 + i), h) for i, h in enumerate(headers[:-1])]
        self.ui.head(r, [*heads, (last_ref, headers[-1])])
        for k, values in enumerate(rows):
            rr, heights = r + 1 + k, [float(ONE_LINE)]
            for i, v in enumerate(values):
                wide = wide_last and i == n - 1
                at, size = f"{col_of(2 + i)}{rr}", 9 if i else 10
                if wide:
                    self.ui.span(f"{at}:{LAST}{rr}", border=UNDER)
                room = _room_from(2 + i) if wide else WIDTHS[1 + i]
                heights.append(_height(v, room, size))
                plain = i == 0 or v not in (GUIDE["empty"], "")
                self.ui.cell(at, v, size=size, bold=first_bold and i == 0,
                             border=UNDER, align=None if (i == 0 or wide) else "center",
                             color=TEXT if plain else MUTED, wrap=True)  # fmt: skip
            self.ui.ws.row_dimensions[rr].height = max(heights)
        self.row = r + 1 + len(rows)


def build(ctx: Build) -> None:
    ws = ctx[Sheet.GUIDE]
    ui = Ui(ws)
    style.paint(ws, 200, 12)
    style.widths(ws, WIDTHS)
    ui.bar(GUIDE["bar"], GUIDE["bar_right"], "B", LAST)
    page = _Page(ui)
    page.lines(GUIDE_GLANCE)
    page.title(GUIDE["start"])
    page.lines(guide_start())
    page.title(GUIDE["example"])
    page.table(GUIDE_EXAMPLE_HEADS, guide_examples(), first_bold=False)
    page.line("", guide_example_note(), muted=True)
    page.line("", GUIDE["between_note"], muted=True)  # #49
    page.title(GUIDE["fields"])
    fields = [(", ".join(kind_name(k) for k in kinds), *cells) for kinds, cells in GUIDE_FIELD_ROWS]
    page.table(GUIDE_FIELD_HEADS, fields)
    page.line("", GUIDE["field_note"], muted=True)
    page.line("", GUIDE["colour_note"], muted=True)  # #289
    page.line("", GUIDE["amount_note"], muted=True)
    page.line("", GUIDE["dividend_note"], muted=True)
    for note in ("roc_note", "corp_numbers_note", "corp_account_note", "corp_cost_note"):  # #75
        page.line("", GUIDE[note], muted=True)
    page.title(GUIDE["sheets"])
    page.lines(GUIDE_SHEETS)
    page.title(GUIDE["stuck"])
    page.table(GUIDE_STUCK_HEADS, GUIDE_STUCK_ROWS, first_bold=False, wide_last=True)
    page.title(GUIDE["how"])
    page.lines(GUIDE_HOW)
