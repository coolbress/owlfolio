"""The holdings calculation sheet ("보유 계산") equals the old builder's, blank and sample."""

from __future__ import annotations

from pathlib import Path

import pytest

from old_build import KINDS, built_digest, stored_digest
from owlfolio.sheet.context import new_build
from owlfolio.sheet.labels import Sheet
from owlfolio.sheet.layout import Hold
from owlfolio.sheet.sheets import holdings


def test_google_finance_is_asked_for_the_code_as_written() -> None:
    """#35: no exchange is added and no other one is tried."""
    ctx = new_build()
    holdings.build(ctx)
    assert ctx[Sheet.HOLDINGS][f"{Hold.QUOTE}5"].value == '=IF($A5="","",$A5)'


@pytest.mark.parametrize("kind", KINDS)
def test_holdings_sheet_equals_the_old_build(kind: str, tmp_path: Path) -> None:
    built = built_digest(holdings.build, Sheet.HOLDINGS, kind, tmp_path)
    assert built == stored_digest(Sheet.HOLDINGS, kind)
