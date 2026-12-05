"""Blank builds in the dollar and the yen, and the dollar's example build (#47), equal
their stored digests (#38). The won's
are checked by test_workbook.py and test_english_workbook.py; the lint over builds in
the won, the dollar and the yen, by test_base_in_formulas.py."""

from __future__ import annotations

import pytest
from openpyxl import Workbook

import base_digests
from english_digests import record
from shared_builds import Builds


@pytest.fixture(scope="module", params=base_digests.BUILDS)
def built(request: pytest.FixtureRequest, builds: Builds) -> tuple[str, Workbook]:
    which = str(request.param)
    base, lang, sample = base_digests.parts(which)
    return which, builds.read(lang, base=base, sample=sample)


def test_every_sheet_of_a_build_in_another_base_equals_its_stored_digest(
    built: tuple[str, Workbook],
) -> None:
    which, wb = built
    now, kept = record(wb), base_digests.stored()[which]
    _, lang, sample = base_digests.parts(which)
    assert now["sheets"] == base_digests.won_sheets(lang, sample)
    digests = now["digests"]
    assert isinstance(digests, dict)
    assert [name for name in digests if digests[name] != kept.get(name)] == []
