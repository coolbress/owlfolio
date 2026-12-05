"""The explicit build context every sheet module receives.

A sheet module is a function `build(ctx: Build) -> None` that writes its own
sheet and nothing else. It reads other sheets' positions from `layout` and its
words from `labels`; no module reads another module's globals.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from openpyxl import Workbook
from openpyxl.worksheet.worksheet import Worksheet

from .. import sample as examples
from ..money import check_base
from . import style
from .labels import Sheet, english, sheet_name

#: Tab colours; the calculation sheets and the guide share the muted one.
TAB_COLORS: dict[Sheet, str] = {
    Sheet.DASHBOARD: style.ACCENT,
    Sheet.INPUT: style.INPUT_FG,
    Sheet.SETTINGS: style.INPUT_FG,  # the other sheet a person writes in
    Sheet.HOLDINGS_VIEW: "81C784",
    Sheet.CURRENCY_VIEW: "BA68C8",
    Sheet.DIVIDENDS: "4AF6C3",
    Sheet.REBALANCE: "4DB6AC",
    Sheet.PERFORMANCE: "FF8A65",
}


@dataclass
class Build:
    """The workbook being built, its sheets by id, and the build's options."""

    wb: Workbook
    sample: bool = False
    sheets: dict[Sheet, Worksheet] = field(default_factory=dict)
    shuffle: int | None = None  # the seed the sample rows are shuffled with, if any
    example: examples.Example = examples.WALKTHROUGH  # what a sample build writes
    base: str = "KRW"  # the base currency (`money.BASES`): every total is in it

    def __getitem__(self, which: Sheet) -> Worksheet:
        return self.sheets[which]


def new_build(
    *, sample: bool = False, shuffle: int | None = None, edge: bool = False, base: str = "KRW"
) -> Build:
    """A workbook holding every sheet under its final name, empty, for the base currency
    `base`.

    The check sheet exists only in a sample build. `shuffle` writes the
    sample's trade rows in an order shuffled with that seed. `edge` makes the
    build a sample build of the second sample (`sample.EDGE_CASES`). A sample build in a
    base with no example raises ValueError (`sample.example_for`).
    """
    wb = Workbook()
    style.remember_styles(wb)
    base = check_base(base)
    sample = sample or edge
    # A blank build writes no example: it keeps the won's, read by nothing.
    example = examples.example_for(base, edge=edge) if sample else examples.WALKTHROUGH
    example = examples.in_english(example) if english() else example
    ctx = Build(wb, sample, shuffle=shuffle, example=example, base=base)
    first = wb.active
    if not isinstance(first, Worksheet):
        msg = "a new workbook has no worksheet"
        raise TypeError(msg)
    for which in Sheet:
        if which is Sheet.CHECK and not sample:
            continue
        ws = first if not ctx.sheets else wb.create_sheet()
        ws.title = sheet_name(which)
        if which is not Sheet.CHECK:
            ws.sheet_properties.tabColor = TAB_COLORS.get(which, style.MUTED)
        ctx.sheets[which] = ws
    return ctx
