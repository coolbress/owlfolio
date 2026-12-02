"""Codes whose quantity is below zero: sold more than was bought, usually a buy row left out.

The holdings view's table and count leave such a code out (its value, below zero when
it has a price, stays in the totals), so the dashboard and the holdings view name it
instead of letting the position vanish silently.
"""

from __future__ import annotations

from . import layout
from .layout import Hold

#: How many codes are named before "and N more".
NAMED = 3


def count() -> str:
    """The number of codes whose quantity is below zero."""
    return f'COUNTIF({layout.holdings(Hold.QTY)},"<0")'


def names() -> str:
    """The first `NAMED` such codes, comma separated."""
    codes, qty = layout.holdings(Hold.CODE), layout.holdings(Hold.QTY)
    return (
        f'TEXTJOIN(", ",TRUE,CHOOSEROWS(FILTER({codes},{qty}<0),SEQUENCE(MIN({NAMED},{count()}))))'
    )
