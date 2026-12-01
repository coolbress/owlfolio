"""The guide sheet ("사용법"): how to use the template, on one sheet.

At a glance, getting started, a worked example, which cells each type takes,
the question each sheet answers, what to do when stuck, and how it
calculates. The old builder's last three sections, which depended on pasting
its Apps Script (automatic recording, the phone app, the code itself), are not
ported: the app creates the sheet and reads and writes it itself.
"""

from __future__ import annotations

from collections.abc import Sequence

from openpyxl.utils import get_column_letter as col_of

from .. import style
from ..context import Build
from ..labels import (
    GUIDE,
    GUIDE_EXAMPLE_HEADS,
    GUIDE_EXAMPLE_NOTE,
    GUIDE_EXAMPLE_ROWS,
    GUIDE_FIELD_HEADS,
    GUIDE_FIELD_NOTE,
    GUIDE_FIELD_ROWS,
    GUIDE_GLANCE,
    GUIDE_HOW,
    GUIDE_SHEETS,
    GUIDE_START,
    GUIDE_STUCK_HEADS,
    GUIDE_STUCK_ROWS,
    Sheet,
    kind_name,
)  # fmt: skip
from ..style import ACCENT, MUTED, TEXT, UNDER
from ..ui import Ui

LAST = "K"  # the guide's last column


class _Page:
    """Writes the guide top to bottom, one row after another."""

    def __init__(self, ui: Ui) -> None:
        self.ui, self.row = ui, 3

    def line(self, label: str, text: str, *, muted: bool = False) -> None:
        r = self.row
        self.ui.cell(f"B{r}", label, bold=True, color=ACCENT if label else TEXT)
        self.ui.cell(f"C{r}", text, color=MUTED if muted else TEXT)
        self.ui.ws.row_dimensions[r].height = 18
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
        """A table from column B; with `wide_last`, the last column runs to `LAST`."""
        r, n = self.row, len(headers)
        last_ref = f"{col_of(1 + n)}:{LAST}" if wide_last else col_of(1 + n)
        heads = [(col_of(2 + i), h) for i, h in enumerate(headers[:-1])]
        self.ui.head(r, [*heads, (last_ref, headers[-1])])
        for k, values in enumerate(rows):
            rr = r + 1 + k
            for i, v in enumerate(values):
                wide = wide_last and i == n - 1
                at = f"{col_of(2 + i)}{rr}"
                if wide:
                    self.ui.span(f"{at}:{LAST}{rr}", border=UNDER)
                plain = i == 0 or v not in (GUIDE["empty"], "")
                self.ui.cell(at, v, size=9 if i else 10, bold=first_bold and i == 0,
                             border=UNDER, align=None if (i == 0 or wide) else "center",
                             color=TEXT if plain else MUTED)  # fmt: skip
        self.row = r + 1 + len(rows)


def build(ctx: Build) -> None:
    ws = ctx[Sheet.GUIDE]
    ui = Ui(ws)
    style.paint(ws, 200, 12)
    style.widths(ws, [2, 30] + [15] * 9 + [2])
    ui.bar(GUIDE["bar"], GUIDE["bar_right"], "B", LAST)
    page = _Page(ui)
    page.lines(GUIDE_GLANCE)
    page.title(GUIDE["start"])
    page.lines(GUIDE_START)
    page.title(GUIDE["example"])
    page.table(GUIDE_EXAMPLE_HEADS, GUIDE_EXAMPLE_ROWS, first_bold=False)
    page.line("", GUIDE_EXAMPLE_NOTE, muted=True)
    page.title(GUIDE["fields"])
    fields = [(", ".join(kind_name(k) for k in kinds), *cells) for kinds, cells in GUIDE_FIELD_ROWS]
    page.table(GUIDE_FIELD_HEADS, fields)
    page.line("", GUIDE_FIELD_NOTE, muted=True)
    page.title(GUIDE["sheets"])
    page.lines(GUIDE_SHEETS)
    page.title(GUIDE["stuck"])
    page.table(GUIDE_STUCK_HEADS, GUIDE_STUCK_ROWS, first_bold=False, wide_last=True)
    page.title(GUIDE["how"])
    page.lines(GUIDE_HOW)
