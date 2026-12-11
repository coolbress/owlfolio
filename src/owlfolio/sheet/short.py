"""Codes and rows the totals do not show as they are, named so that none vanishes silently.

A code whose quantity is below zero (sold more than was bought, usually a buy row left
out): the holdings view's table and count leave it out, its value stays in the totals.
A code whose currency is unknown (none written, Google has none, no near-certain guess,
#38): every one of its trade rows is left out of every total until a currency is typed.
The dashboard and the holdings view name both kinds.
A buy or a sale with a wrong quantity is left out too (#224): the dashboard counts such rows.
A trade with no amount is not left out but counts as 0 (#360): the dashboard counts those too.
"""

from __future__ import annotations

from ..trades import Kind
from . import layout
from .labels import INPUT, Sheet
from .layout import Found, Hold, Tx
from .refs import any_of

#: How many codes are named before "and N more".
NAMED = 3


def wrong_quantity(kc: str, qty: str) -> str:
    """1 on a buy or a sale whose quantity is not a number above 0, in an array formula
    (`reference.wrong_quantity`, #224): such a row is left out whole. Text compares as above
    any number, so ISNUMBER comes too; an error is no number."""
    trade = any_of(kc, Kind.BUY.value, Kind.SELL.value)
    return f"{trade}*(1-IFERROR(ISNUMBER({qty})*({qty}>0),0))"


def wrong_quantity_line(words: str, end: str) -> str:
    """`words`, the number of rows left out for their quantity, then `end`; "" when there are
    none. The trade calculation flags each such row that has a type and a date (`Tx.WRONG_QTY`);
    one with no date is in no total anyway."""
    flags = layout.column(Sheet.TRADES, Tx.WRONG_QTY, layout.TRADE_FIRST_ROW)
    return f'LET(n,SUM({flags}),IF(n>0,"{words}"&n&"{end}",""))'


def missing_amount_line(words: str, end: str) -> str:
    """`words`, the number of input rows whose check asks for the amount, then `end`; "" when
    there are none (#360). Such a row is not left out: it counts as 0, so the totals are
    short. The check shows a row's first problem only: a buy or a sale marked for its quantity
    is counted by `wrong_quantity_line`, and a row marked for another earlier reason (its
    date, its code) is counted here only once that is fixed (decided 2026-12-11)."""
    return (f'LET(n,COUNTIF({layout.TRADE_CHECKS.ref()},"{INPUT["need_amount"]}"),'
            f'IF(n>0,"{words}"&n&"{end}",""))')  # fmt: skip


def count(*, unknown: bool = False) -> str:
    """The number of codes below zero, or with `unknown` of codes whose currency is unknown:
    those the settings sheet's list of codes found marks so."""
    if unknown:
        return f'COUNTIF({_found(Found.CHECK)},"{INPUT["need_currency"]}")'
    return f'COUNTIF({layout.holdings(Hold.QTY)},"<0")'


def _found(col: str) -> str:
    """A column of the list of codes found (`layout.TICKERS_FOUND`), on the sheet it is on."""
    return layout.column_area(layout.TICKERS_FOUND, col)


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
