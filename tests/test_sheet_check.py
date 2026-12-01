"""The check sheet ("검증") equals the old builder's; it exists in the sample build only."""

from __future__ import annotations

from pathlib import Path

from old_build import built_digest, stored_digest
from owlfolio.sheet.context import new_build
from owlfolio.sheet.labels import Sheet
from owlfolio.sheet.sheets import check


def test_the_check_sheet_compares_the_26_quantities() -> None:
    """What should happen: once imported, the check sheet says every item matches."""
    ctx = new_build(sample=True)
    check.build(ctx)
    ws = ctx[Sheet.CHECK]
    summary = str(ws["A2"].value)
    assert ',"모두 일치 (26개)",' in summary
    assert 'COUNTIF(D5:D30,"일치")=26' in summary
    assert ws["A31"].value is None


def test_the_blank_build_has_no_check_sheet() -> None:
    ctx = new_build()
    check.build(ctx)
    assert Sheet.CHECK not in ctx.sheets


def test_check_sheet_equals_the_old_build(tmp_path: Path) -> None:
    built = built_digest(check.build, Sheet.CHECK, "sample", tmp_path)
    assert built == stored_digest(Sheet.CHECK, "sample")
