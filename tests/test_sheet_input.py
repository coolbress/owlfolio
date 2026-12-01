"""The input sheet ("입력"): its stored digest, and no demand for date order.

The digest covers its values, formulas, data validations and conditional
formats; the sample build adds the example trades, names, targets and settings.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from old_build import KINDS, built_digest, stored_digest
from owlfolio.sheet.context import new_build
from owlfolio.sheet.labels import Sheet
from owlfolio.sheet.layout import Check, In
from owlfolio.sheet.sheets import inputs


@pytest.mark.parametrize("kind", KINDS)
def test_input_sheet_equals_its_stored_digest(kind: str, tmp_path: Path) -> None:
    built = built_digest(inputs.build, Sheet.INPUT, kind, tmp_path)
    assert built == stored_digest(Sheet.INPUT, kind)


def test_a_date_earlier_than_the_row_above_is_not_flagged() -> None:
    ctx = new_build(sample=False)
    inputs.build(ctx)
    ws = ctx[Sheet.INPUT]
    above = f"${In.DAY}${inputs.FIRST - 1}:"
    assert above not in ws[f"{Check.MESSAGE}{inputs.FIRST}"].value
    for rng in ws.conditional_formatting:
        assert not str(rng.sqref).startswith(f"{In.DAY}{inputs.FIRST + 1}:"), rng.sqref
