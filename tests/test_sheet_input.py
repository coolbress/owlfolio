"""The input sheet ("입력") equals the old builder's, blank and sample.

The digest covers its values, formulas, data validations and conditional
formats; the sample build adds the example trades, names, targets and settings.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from old_build import KINDS, built_digest, stored_digest
from owlfolio.sheet.labels import Sheet
from owlfolio.sheet.sheets import inputs


@pytest.mark.parametrize("kind", KINDS)
def test_input_sheet_equals_the_old_build(kind: str, tmp_path: Path) -> None:
    built = built_digest(inputs.build, Sheet.INPUT, kind, tmp_path)
    assert built == stored_digest(Sheet.INPUT, kind)
