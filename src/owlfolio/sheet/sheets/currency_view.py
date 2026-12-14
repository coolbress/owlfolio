"""The currency view ("통화·환전"): the same assets in won and in dollars.

The currency sheet calculates; this sheet lays its values out: assets per
currency, how the exchanges went, and each rate's last three months. Nothing is
written here.
"""

from __future__ import annotations

from typing import Final

from openpyxl.styles import Font

from ... import money
from ...money import PER_100, rate_sentence, rate_way
from .. import cash, layout, style
from ..context import Build
from ..labels import (
    CURRENCY_VIEW,
    CURRENCY_VIEW_FX_HEADS,
    CURRENCY_VIEW_HEADS,
    CURRENCY_VIEW_TREND_HEADS,
    Sheet,
    english,
    sheet_name,
)  # fmt: skip
from ..layout import Cur, Tx
from ..refs import Later, down, joined, sheet
from ..style import ACCENT, ALERT, AMOUNT, F_FX, F_KRW, F_LOCAL, F_RATE, MUTED, UNDER, updown
from ..ui import Look, Ui
from .currencies import nth

t = CURRENCY_VIEW
SIGNED = '+#,##0;-#,##0;"-"'
SIGNED_PCT = '+0.0%;-0.0%;"-"'
CUR = Later(lambda: sheet(sheet_name(Sheet.CURRENCIES)))
FIRST = layout.CURRENCY_FIRST_ROW
LISTED = layout.CV_ROWS  # rows of currencies: the base and the largest foreign ones after it
FOREIGN = LISTED - 1
LAST = LISTED  # the rank the tables' last row shows, or from which on it groups (#258)
#: The exchanges table's columns that hold amounts in the base, so the last row can sum them.
SUMMED: Final = (Cur.SPENT, Cur.GOT, Cur.FX_GAIN, Cur.FX_OPEN)
#: The exchanges table's realised FX column (K) is 14 wide in Korean, so that
#: `실현 환차손익` shows whole on the heading's first line (#146); English keeps 12.
WIDTHS_EN = {"K": 12}


#: The currency sheet's columns that hold a rate into the base, shown the way that is 1
#: or more (#47).
RATES: Final = (Cur.RATE, Cur.AVG_BUY, Cur.AVG_SELL, Cur.NOW)


def cur(col: str, row: int) -> str:
    """A relative reference to one cell of the currency sheet."""
    return f"{CUR}{col}{row}"


def at(col: str, k: int) -> str:
    """`col` of the currency ranked `k`: the base first, then by value (#258)."""
    return nth(col, k, str(CUR))


def _shown(k: int, col: str) -> str:
    """The rate in `col` of the currency ranked `k`, the way its today's rate reads."""
    way = rate_way("cv_code", "cv_value", by="cv_by").value
    return (f"LET(cv_code,{at(Cur.CODE, k)},cv_value,{at(col, k)},cv_by,{at(Cur.RATE, k)},"
            f"{way})")  # fmt: skip


def _ranks() -> str:
    return down(Cur.RANK, FIRST, str(CUR))


def _rest_count() -> str:
    """How many currencies the last row stands for: those ranked `LAST` and after."""
    return f'COUNTIF({_ranks()},">={LAST}")'


def _formula(k: int, value: str, other: str = '""') -> str:
    """A table cell showing `value` of the currency ranked `k`. The last row shows `other`
    instead when it stands for more than one currency (#150)."""
    if k != LAST:
        return f"={value}"
    return f"=IF({_rest_count()}>1,{other},{value})"


def _total(col: str) -> str:
    return f'SUMIF({_ranks()},">={LAST}",{down(col, FIRST, str(CUR))})'


def _code(k: int) -> str:
    """The currency's code; on a last row for several, `그 밖 · GBP CHF SGD`, largest first,
    from four on how many they are."""
    if k != LAST:
        return f"={at(Cur.CODE, k)}"
    past = f"{_ranks()}>={LAST}"
    codes = f"SORT(FILTER({down(Cur.CODE, FIRST, str(CUR))},{past}),FILTER({_ranks()},{past}),TRUE)"
    many = joined(t["other_many"], n="other_n")
    few = joined(t["other"], codes=f'TEXTJOIN(" ",TRUE,{codes})')
    return (f"=LET(other_n,{_rest_count()},"
            f"IF(other_n>1,IF(other_n>3,{many},{few}),{at(Cur.CODE, k)}))")  # fmt: skip


def build(ctx: Build) -> None:
    ws = ctx[Sheet.CURRENCY_VIEW]
    ui = Ui(ws)
    style.paint(ws, 45, 16)
    # The exchanges table's amounts (C, D, F, G and L: bought, spent, sold, received, cash)
    # are 15 wide, to hold 7,000,000.00 with the fit tests' spare (#47 piece 14).
    widths = [2, 24, 15, 15, 12, 15, 15, 12, 12, 12, 14, 15, 12, 12, 2]
    style.widths(ws, style.changed(widths, WIDTHS_EN) if english() else widths)
    _cards(ui)
    _by_currency(ui)
    _exchanges(ui)
    _trends(ui)


def _cards(ui: Ui) -> None:
    total, base, fx = layout.TOTAL_KRW.ref(), layout.BASE.ref(), layout.CHOSEN_FOREIGN.ref()
    krw, foreign = layout.KRW_ASSETS, layout.FOREIGN_ASSETS
    table = down(Cur.CODE, FIRST, str(CUR), Cur.VS_BUY)

    def top(col: str) -> str:
        """The chosen foreign currency's value in column `col` of the currency sheet (#38,
        #48): the largest held, unless the person picked another."""
        return f"IFERROR(VLOOKUP({fx},{table},{layout.nth(Cur.CODE, col)},FALSE),0)"

    avg = top(Cur.AVG_BUY)
    ui.bar(t["bar"], t["bar_right"])
    ui.kpi("B", "B", t["total"], f"={total}", F_KRW, f'="{t["total_sub"]}"', color=ACCENT, size=17)
    ui.kpi("C", "D", t["base"], f"={base}", None, f'="{t["base_sub"]}"')
    for c1, c2, label, cell in (("E", "F", t["krw"], krw), ("G", "H", t["foreign"], foreign)):
        at = cur(cell.col, cell.row)
        ui.kpi(
            c1,
            c2,
            label,
            f"=IF({total}=0,0,{at}/{total})",
            "0.0%",
            f'=TEXT({at},"{AMOUNT}")&"{t["won"]}"',
        )

    # Today's rate and the average, the way that is 1 or more (#47); both read the way
    # today's does, and the label names the pair: "지금 · 1 USD당 KRW".
    named = f"LET(fx_code,{fx},now_rate,{top(Cur.RATE)},avg_rate,{avg},"

    def card(word: str, at: str, of: str) -> tuple[str, str]:
        way = rate_way("fx_code", of, by="now_rate")
        pair = joined(t["pair"], n=way.n, a=way.left, b=way.right)
        label = f'={named}IF(fx_code="","{word}","{at}"&{pair}))'
        return label, f'={named}IF({of}=0,"",{way.value}))'

    # Not Google's when it is an exchange's own rate (#47): that exchange's date instead.
    days = down(Cur.CODE, FIRST, str(CUR), Cur.TRADE_DAY)
    day = f'IFERROR(VLOOKUP({fx},{days},{layout.nth(Cur.CODE, Cur.TRADE_DAY)},FALSE),"")'
    sub = f'=IF({day}="","{t["rate_sub"]}",TEXT({day},"yyyy-mm-dd")&"{t["trade_rate"]}")'
    ui.kpi("I", "J", *card(t["rate_now"], t["rate_now_at"], "now_rate"), F_RATE, sub)
    ui.kpi(
        "K",
        "L",
        *card(t["avg"], t["avg_at"], "avg_rate"),
        F_RATE,
        f'=IF({avg}=0,"{t["no_fx"]}",{top(Cur.VS_BUY)})',
        t["avg_fmt"],
    )
    ui.kpi("M", "N", t["fx_gain"], f"=SUM({layout.trades(Tx.FX_GAIN)})+{layout.FX_GAIN_OPEN.ref()}",
           "+#,##0;-#,##0;0", f'="{t["fx_gain_sub"]}"', colored=True)  # fmt: skip
    updown(ui.ws, "K5")
    ui.span("B6:N6", size=9, color=ALERT, bold=True,
            value=f'=IF({cash.any_below()},"{t["negative"]}","")')  # fmt: skip
    ui.ws.row_dimensions[6].height = 18


def _by_currency(ui: Ui) -> None:
    ui.section(7, t["by_currency"])
    ui.head(8, list(CURRENCY_VIEW_HEADS.items()))
    for i in range(LISTED):
        r, k = 9 + i, 1 + i
        ui.td(f"B{r}", _code(k), bold=True, align="center")
        # Stocks and cash are each in their own currency: no sum of several (#150).
        ui.span(f"C{r}:D{r}", value=_formula(k, at(Cur.STOCK, k)), fmt=F_LOCAL, align="right",
                border=UNDER)  # fmt: skip
        ui.span(f"E{r}:F{r}", value=_formula(k, at(Cur.CASH, k)), fmt=F_LOCAL, align="right",
                border=UNDER)  # fmt: skip
        ui.td(f"G{r}", _formula(k, _shown(k, Cur.RATE)), F_RATE, align="right", color=MUTED)
        ui.span(f"H{r}:I{r}", value=_formula(k, at(Cur.KRW, k), _total(Cur.KRW)), fmt=F_KRW,
                align="right", border=UNDER, bold=True)  # fmt: skip
        # The share sits in J, where the value in dollars was until #38, and its bar widens.
        share = _formula(k, at(Cur.SHARE, k), _total(Cur.SHARE))
        ui.td(f"J{r}", share, '0.0%;-0.0%;"-"', align="right")
        ui.span(f"K{r}:N{r}", value=ui.spark(f"MIN(MAX(N(J{r}),0),1)", "acc"), border=UNDER)
    ui.td("B15", t["sum"], bold=True, align="center", color=ACCENT)
    for rng in ("C15:D15", "E15:F15", "K15:N15"):
        ui.span(rng, border=UNDER)
    ui.td("G15")
    ui.span("H15:I15", value=f"={layout.TOTAL_KRW.ref()}", fmt=F_KRW, align="right",
            border=UNDER, bold=True, color=ACCENT)  # fmt: skip
    ui.td("J15", "=SUM(J9:J14)", "0.0%", align="right", bold=True)
    negative = style.cell_is("lessThan", "0", Font(color=ALERT, bold=True))
    ui.ws.conditional_formatting.add("E9:E14", negative)
    ui.ws.row_dimensions[16].height = 10


def _exchanges(ui: Ui) -> None:
    """How each foreign currency was bought and sold (the rows after KRW)."""
    ui.section(17, t["exchanges"])
    ui.head(18, list(CURRENCY_VIEW_FX_HEADS.items()))
    columns: tuple[tuple[str, str, Look], ...] = (
               (Cur.BOUGHT, F_LOCAL, {}), (Cur.SPENT, F_KRW, {}),
               (Cur.AVG_BUY, F_FX, {"bold": True}), (Cur.SOLD, F_LOCAL, {}), (Cur.GOT, F_KRW, {}),
               (Cur.AVG_SELL, F_FX, {}), (Cur.NOW, F_RATE, {"color": MUTED}),
               (Cur.VS_BUY, SIGNED_PCT, {}), (Cur.FX_GAIN, SIGNED, {}), (Cur.CASH, F_LOCAL, {}),
               (Cur.FX_OPEN, SIGNED, {}))  # fmt: skip
    for i in range(FOREIGN):
        r, k = 19 + i, 2 + i  # the base, ranked 1, has no exchanges
        ui.td(f"B{r}", _code(k), bold=True, align="center")
        for n, (col, fmt, extra) in enumerate(columns):
            cell = f"{chr(ord('C') + n)}{r}"
            value = _shown(k, col) if col in RATES else at(col, k)
            other = _total(col) if col in SUMMED else '""'
            look: Look = {"align": "right", **extra}
            ui.td(cell, _formula(k, value, other), fmt, **look)
        ui.td(f"N{r}")
    updown(ui.ws, "J19:K23")
    updown(ui.ws, "M19:M23")
    ui.span("B24:N24", size=8, color=MUTED, value=t["exchanges_note"])
    ui.ws.row_dimensions[25].height = 10


def _trends(ui: Ui) -> None:
    ui.section(26, t["trend"] + (t["trend_per_100"] if money.base() in PER_100 else ""))
    ui.head(27, list(CURRENCY_VIEW_TREND_HEADS.items()))
    line = layout.SPARK["line"].ref()
    for i in range(FOREIGN):
        r = layout.CV_TREND_FIRST + i
        pair = f'"CURRENCY:"&$B{r}&{layout.BASE.ref()}'
        ago = f'INDEX(GOOGLEFINANCE({pair},"price",TODAY()-90,TODAY()-80),2,2)'
        k = 2 + i  # as the exchanges table (#258)
        rate = at(Cur.RATE, k)
        ui.td(f"B{r}", f"={at(Cur.CODE, k)}", bold=True, align="center")
        # "1 USD = 1,400.00 KRW", both codes, the way that is 1 or more (#47).
        ui.span(f"C{r}:D{r}", value=f'=IF(OR($B{r}="",N({rate})<=0),"",'
                f"{rate_sentence(f'$B{r}', rate)})", align="right", border=UNDER)  # fmt: skip
        # The change of the currency's value in the base, whichever way the rate reads.
        ui.td(f"E{r}", f'=IFERROR({rate}/{ago}-1,"")', SIGNED_PCT, align="right")
        # Google has no history for a currency it cannot fetch: the date of the exchange whose
        # rate is used instead shows there, in grey (#47).
        day = at(Cur.TRADE_DAY, k)
        instead = f'IF({day}="","",TEXT({day},"yyyy-mm-dd")&"{t["trade_rate"]}")'
        history = f'GOOGLEFINANCE({pair},"price",TODAY()-90,TODAY())'
        chart = f"=IFERROR(SPARKLINE({history},{line}),{instead})"
        ui.span(f"F{r}:N{r}", border=UNDER, value=chart, size=9, color=MUTED)
        ui.ws.row_dimensions[r].height = 26
    updown(ui.ws, f"E{layout.CV_TREND_FIRST}:E{layout.CV_LAST_ROW}")
