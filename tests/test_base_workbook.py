"""Blank builds in the dollar and the yen equal their stored digests (#38). The won's
are checked by test_workbook.py and test_english_workbook.py; the lint over builds in
the won, the dollar and the yen, by test_base_in_formulas.py."""

from __future__ import annotations

import pytest
from openpyxl import Workbook

import base_digests
from english_digests import record


@pytest.fixture(scope="module", params=base_digests.BUILDS)
def built(request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory
          ) -> tuple[str, Workbook]:  # fmt: skip
    which = str(request.param)
    return which, base_digests.built(which, tmp_path_factory.mktemp(which))


def test_every_sheet_of_a_build_in_another_base_equals_its_stored_digest(
    built: tuple[str, Workbook],
) -> None:
    which, wb = built
    now, kept = record(wb), base_digests.stored()[which]
    assert now["sheets"] == base_digests.won_sheets(which.split("-")[1])
    digests = now["digests"]
    assert isinstance(digests, dict)
    assert [name for name in digests if digests[name] != kept.get(name)] == []
