"""The currency view ("통화·환전") equals the old builder's, blank and sample."""

from __future__ import annotations

from pathlib import Path

import pytest

from old_build import KINDS, built_digest, stored_digest
from owlfolio.sheet.labels import Sheet
from owlfolio.sheet.sheets import currency_view


@pytest.mark.parametrize("kind", KINDS)
def test_currency_view_equals_the_old_build(kind: str, tmp_path: Path) -> None:
    built = built_digest(currency_view.build, Sheet.CURRENCY_VIEW, kind, tmp_path)
    assert built == stored_digest(Sheet.CURRENCY_VIEW, kind)
