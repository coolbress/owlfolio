"""The lists sheet ("환율과 목록") equals the old builder's, blank and sample."""

from __future__ import annotations

from pathlib import Path

import pytest

from old_build import KINDS, built_digest, stored_digest
from owlfolio.sheet.labels import Sheet
from owlfolio.sheet.sheets import lists


@pytest.mark.parametrize("kind", KINDS)
def test_lists_sheet_equals_the_old_build(kind: str, tmp_path: Path) -> None:
    assert built_digest(lists.build, Sheet.LISTS, kind, tmp_path) == stored_digest(
        Sheet.LISTS, kind
    )
