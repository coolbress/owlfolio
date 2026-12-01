"""The dashboard ("대시보드") equals the old builder's, blank and sample."""

from __future__ import annotations

from pathlib import Path

import pytest

from old_build import KINDS, built_digest, stored_digest
from owlfolio.sheet.labels import Sheet
from owlfolio.sheet.sheets import dashboard


@pytest.mark.parametrize("kind", KINDS)
def test_dashboard_equals_the_old_build(kind: str, tmp_path: Path) -> None:
    built = built_digest(dashboard.build, Sheet.DASHBOARD, kind, tmp_path)
    assert built == stored_digest(Sheet.DASHBOARD, kind)
