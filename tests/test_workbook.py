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
from openpyxl import Workbook, load_workbook

from old_build import KINDS, STORED
from owlfolio.sheet.digest import digest, sheets
from owlfolio.sheet.lint import lint
from owlfolio.sheet.workbook import build_workbook

GUIDE = "사용법"
GUIDE_PREFIX = json.loads(
    Path(__file__).with_name("data").joinpath("old_guide_prefix.json").read_text()
)


@pytest.fixture(scope="module", params=KINDS)
def built(
    request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory
) -> tuple[str, Workbook]:
    kind = str(request.param)
    path = tmp_path_factory.mktemp(kind) / f"{kind}.xlsx"
    build_workbook(sample=kind == "sample").save(path)
    return kind, load_workbook(path)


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


def test_the_lint_finds_nothing(built: tuple[str, Workbook]) -> None:
    _, wb = built
    assert [str(p) for p in lint(wb)] == []
