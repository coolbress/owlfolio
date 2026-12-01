"""The dividends sheet ("배당") equals the old builder's, blank and sample."""

from __future__ import annotations

from pathlib import Path

import pytest

from old_build import KINDS, built_digest, stored_digest
from owlfolio.sheet.labels import Sheet
from owlfolio.sheet.sheets import dividends


@pytest.mark.parametrize("kind", KINDS)
def test_dividends_sheet_equals_the_old_build(kind: str, tmp_path: Path) -> None:
    built = built_digest(dividends.build, Sheet.DIVIDENDS, kind, tmp_path)
    assert built == stored_digest(Sheet.DIVIDENDS, kind)
