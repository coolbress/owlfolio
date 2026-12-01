"""The currency calculation sheet ("통화 계산") equals the old builder's, blank and sample."""

from __future__ import annotations

from pathlib import Path

import pytest

from old_build import KINDS, built_digest, stored_digest
from owlfolio.sheet.labels import Sheet
from owlfolio.sheet.sheets import currencies


@pytest.mark.parametrize("kind", KINDS)
def test_currency_sheet_equals_the_old_build(kind: str, tmp_path: Path) -> None:
    built = built_digest(currencies.build, Sheet.CURRENCIES, kind, tmp_path)
    assert built == stored_digest(Sheet.CURRENCIES, kind)
