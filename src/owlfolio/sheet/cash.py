"""Cash below zero, per currency: the one test the dashboard and the currency view share (#47).

Each currency's cash is the currency sheet's cash column, in its own units, the base first.
A balance within `reference.DUST` of zero is zero, as on the trades sheet: cents spent to
the last cent can leave a remainder of 1e-17, which is not cash below zero.
"""

from __future__ import annotations

from ..reference import DUST
from . import layout
from .layout import Cur


def _column(col: str) -> str:
    return layout.column_area(layout.CURRENCY_READ, col)


def any_below() -> str:
    """True when any currency's cash is below zero."""
    return f'COUNTIF({_column(Cur.CASH)},"<-{DUST}")>0'


def codes_below() -> str:
    """The codes of the currencies whose cash is below zero, comma separated, base first."""
    return f'TEXTJOIN(", ",TRUE,FILTER({_column(Cur.CODE)},{_column(Cur.CASH)}<-{DUST}))'
