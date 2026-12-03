"""Codes the totals do not show as they are, named so that none vanishes silently.

A code whose quantity is below zero (sold more than was bought, usually a buy row left
out): the holdings view's table and count leave it out, its value stays in the totals.
A code whose currency is unknown (none written, Google has none, no near-certain guess,
#38): every one of its trade rows is left out of every total until a currency is typed.
The dashboard and the holdings view name both kinds.
"""

from __future__ import annotations

from . import layout
from .labels import INPUT, Sheet, sheet_name
from .layout import Found, Hold
from .refs import sheet

#: How many codes are named before "and N more".
NAMED = 3


def count(*, unknown: bool = False) -> str:
    """The number of codes below zero, or with `unknown` of codes whose currency is unknown:
    those the input sheet's list of codes found marks so."""
    if unknown:
        return f'COUNTIF({_found(Found.CHECK)},"{INPUT["need_currency"]}")'
    return f'COUNTIF({layout.holdings(Hold.QTY)},"<0")'


def _found(col: str) -> str:
    """A column of the input sheet's list of codes found (`layout.TICKERS_FOUND`)."""
    area = layout.TICKERS_FOUND
    return f"{sheet(sheet_name(Sheet.INPUT))}${col}${area.first_row}:${col}${area.last_row}"


def names(*, unknown: bool = False) -> str:
    """The first `NAMED` such codes, comma separated."""
    if unknown:
        codes = _found(Found.CODE)
        which = f'{_found(Found.CHECK)}="{INPUT["need_currency"]}"'
    else:
        codes = layout.holdings(Hold.CODE)
        which = f"{layout.holdings(Hold.QTY)}<0"
    return (
        f'TEXTJOIN(", ",TRUE,CHOOSEROWS(FILTER({codes},{which}),'
        f"SEQUENCE(MIN({NAMED},{count(unknown=unknown)}))))"
    )


def line(words: str, end: str, more: str, more_end: str, *, unknown: bool = False) -> str:
    """`words`, the codes named, "and N more" past `NAMED`, then `end`; "" when there are none."""
    n = count(unknown=unknown)
    rest = f'IF({n}>{NAMED},"{more}"&({n}-{NAMED})&"{more_end}","")'
    return f'IF({n}>0,"{words}"&{names(unknown=unknown)}&{rest}&"{end}","")'
