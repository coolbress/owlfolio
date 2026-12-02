"""The dashboard ("대시보드") equals the old builder's, blank and sample."""

from __future__ import annotations

from pathlib import Path

import pytest

from old_build import KINDS, built_digest, stored_digest
from owlfolio.sheet import layout
from owlfolio.sheet.context import new_build
from owlfolio.sheet.labels import REBALANCE, Sheet
from owlfolio.sheet.sheets import dashboard


@pytest.mark.parametrize("kind", KINDS)
def test_dashboard_equals_the_old_build(kind: str, tmp_path: Path) -> None:
    built = built_digest(dashboard.build, Sheet.DASHBOARD, kind, tmp_path)
    assert built == stored_digest(Sheet.DASHBOARD, kind)


def test_the_rebalance_signal_counts_gaps_not_verdict_words() -> None:
    """A gap beyond the tolerance either way is a code to trade; the verdict's words are
    for reading, so renaming them cannot change the count (#36). The count is every
    gap less those the verdict keeps (ABS(gap)<=tolerance), with an empty tolerance
    read as 0 and a negative one keeping none, as the verdict reads them."""
    ctx = new_build()
    dashboard.build(ctx)
    ws = ctx[Sheet.DASHBOARD]
    signals = [str(ws[f"{col}{r}"].value) for col in "CD" for r in range(1, ws.max_row + 1)]
    gaps = "'리밸런싱'!$I$23:$I$72"
    tol = "N('리밸런싱'!$M$4)"
    counted = f'(COUNT({gaps})-COUNTIFS({gaps},">="&-{tol},{gaps},"<="&{tol}))'
    assert [s for s in signals if counted in s]
    words = (REBALANCE["buy"], REBALANCE["sell"], REBALANCE["keep"])
    assert [s for s in signals if layout.RB_VERDICT.ref() in s] == []
    assert [s for s in signals if any(f'"{w}"' in s for w in words)] == []
