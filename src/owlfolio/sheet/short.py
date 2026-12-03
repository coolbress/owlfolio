"""Codes the totals do not show as they are, named so that none vanishes silently.

A code whose quantity is below zero (sold more than was bought, usually a buy row left
out): the holdings view's table and count leave it out, its value stays in the totals.
A code whose currency is unknown (none written, Google has none, no near-certain guess,
#38): every one of its trade rows is left out of every total until a currency is typed.
The dashboard and the holdings view name both kinds.
"""

from __future__ import annotations

from . import layout
from .layout import Hold

#: How many codes are named before "and N more".
NAMED = 3


def count(*, unknown: bool = False) -> str:
    """The number of codes below zero, or with `unknown` of codes whose currency is unknown."""
    if unknown:
        return f'COUNTIFS({layout.holdings(Hold.CODE)},"<>",{layout.holdings(Hold.CUR)},"")'
    return f'COUNTIF({layout.holdings(Hold.QTY)},"<0")'


def names(*, unknown: bool = False) -> str:
    """The first `NAMED` such codes, comma separated."""
    codes, qty, cur = (layout.holdings(c) for c in (Hold.CODE, Hold.QTY, Hold.CUR))
    which = f'({codes}<>"")*({cur}="")' if unknown else f"{qty}<0"
    return (
        f'TEXTJOIN(", ",TRUE,CHOOSEROWS(FILTER({codes},{which}),'
        f"SEQUENCE(MIN({NAMED},{count(unknown=unknown)}))))"
    )


def line(words: str, end: str, more: str, more_end: str, *, unknown: bool = False) -> str:
    """`words`, the codes named, "and N more" past `NAMED`, then `end`; "" when there are none."""
    n = count(unknown=unknown)
    rest = f'IF({n}>{NAMED},"{more}"&({n}-{NAMED})&"{more_end}","")'
    return f'IF({n}>0,"{words}"&{names(unknown=unknown)}&{rest}&"{end}","")'
