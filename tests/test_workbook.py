"""The whole workbook, as the build command will write it (the second agreed seam).

Built and reloaded from a file, it has the old builder's sheets in order with
their visibility, every sheet equals the old builder's (the guide above its
left-out Apps Script sections, docs/builder/port.md), and the lint finds no
problem, for the blank and the sample build.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from openpyxl import Workbook
from openpyxl.utils import get_column_letter

from old_build import KINDS, STORED
from owlfolio.sheet.digest import digest, sheets
from owlfolio.sheet.finalize import GOOGLE_ROWS
from owlfolio.sheet.lint import lint
from shared_builds import Builds

GUIDE = "사용법"
GUIDE_PREFIX = json.loads(
    Path(__file__).with_name("data").joinpath("old_guide_prefix.json").read_text()
)


@pytest.fixture(scope="module", params=KINDS)
def built(request: pytest.FixtureRequest, builds: Builds) -> tuple[str, Workbook]:
    kind = str(request.param)
    return kind, builds.read("ko", sample=kind == "sample")


def test_sheet_names_order_and_visibility(built: tuple[str, Workbook]) -> None:
    kind, wb = built
    assert sheets(wb) == STORED[kind]["sheets"]


def test_every_sheet_equals_the_old_build(built: tuple[str, Workbook]) -> None:
    kind, wb = built
    differ = [
        ws.title
        for ws in wb.worksheets
        if ws.title != GUIDE and digest(ws) != STORED[kind]["digests"][ws.title]
    ]
    assert differ == []


def test_the_guide_equals_the_old_build_above_its_left_out_sections(
    built: tuple[str, Workbook],
) -> None:
    kind, wb = built
    assert digest(wb[GUIDE], GUIDE_PREFIX["before_row"]) == GUIDE_PREFIX[kind]


#: Each view's last row and column in use, as the old builder trimmed them (the
#: guide ends at 69 instead of 607, docs/builder/port.md). The dashboard lists every
#: warning below the parts' total since #300; the holdings view gained a cost column and its
#: rows moved up four in #347, then a role column (S) and its note on row 58. The list gained
#: a row for the missing-amount kind in #360 and one for the codes at cost in #50. The
#: performance sheet has a row for each day of the five years of history (#50).
TRIMMED = {"대시보드": (76, 26), "보유종목": (58, 19), "통화·환전": (32, 14), "배당": (31, 24),
           "리밸런싱": (73, 17), "성과": (1878, 14), GUIDE: (101, 11)}  # fmt: skip


@pytest.mark.parametrize(("title", "edge"), TRIMMED.items())
def test_each_view_is_trimmed_below_and_beside_what_it_uses(
    built: tuple[str, Workbook], title: str, edge: tuple[int, int]
) -> None:
    _, wb = built
    ws, (last_row, last_col) = wb[title], edge
    assert ws.row_dimensions[last_row].height not in (None, 409)
    assert [ws.row_dimensions[r].height for r in range(last_row + 1, last_row + 4)] == [409] * 3
    # Google Sheets makes 1,000 rows, or as many as the sheet has: none is left to hide past that.
    assert ws.row_dimensions[last_row + 4].hidden or last_row + 3 >= max(GOOGLE_ROWS, ws.max_row)
    margin = [get_column_letter(c) for c in (last_col + 1, last_col + 2)]
    assert [ws.column_dimensions[c].width for c in margin] == [255, 255]
    assert ws.column_dimensions[get_column_letter(last_col + 3)].hidden


def test_the_lint_finds_nothing(built: tuple[str, Workbook]) -> None:
    _, wb = built
    assert [str(p) for p in lint(wb)] == []
