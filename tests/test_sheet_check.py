"""The check sheet ("검증") equals the old builder's; it exists in the sample build only."""

from __future__ import annotations

from pathlib import Path

from old_build import built_digest, stored_digest
from owlfolio.sheet.labels import Sheet
from owlfolio.sheet.sheets import check


def test_check_sheet_equals_the_old_build(tmp_path: Path) -> None:
    built = built_digest(check.build, Sheet.CHECK, "sample", tmp_path)
    assert built == stored_digest(Sheet.CHECK, "sample")
