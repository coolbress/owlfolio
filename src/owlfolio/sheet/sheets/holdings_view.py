"""The holdings view ("보유종목"): the codes held, largest first, and those sold out.

The holdings sheet calculates; this sheet lays its values out. Nothing is
written here.
"""

from __future__ import annotations

from collections.abc import Callable

from openpyxl.styles import Font

from .. import layout, short, style
from ..context import Build
from ..labels import (
    HOLDINGS_VIEW,
    HOLDINGS_VIEW_CLOSED_HEADS,
    HOLDINGS_VIEW_HEADS,
    SHORT,
    Sheet,
    english,
)
from ..layout import Hold, Set, Tx
from ..refs import Later
from ..style import ACCENT, ALERT, BG, DOWN, F_KRW, F_PRICE, F_QTY, MUTED, UNDER, UP, updown, when
from ..ui import Ui

t = HOLDINGS_VIEW
tc, hc = layout.trades, layout.holdings
SIGNED = '+#,##0;-#,##0;"-"'
SIGNED_PCT = '+0.0%;-0.0%;"-"'
SIGNED_0 = "+#,##0;-#,##0;0"
STOCK = Later(lambda: f"SUM({hc(Hold.VALUE_KRW)})")
COST = Later(lambda: f"SUM({hc(Hold.COST_KRW)})")
HELPER = "R"  # each row's holdings-sheet row, black on black (not hidden)
BY_ACCOUNT = "P"  # where a held code's shares are, one line of text (#75)
#: In English, `Foreign stocks · KRW` (K) and the heading `Quantity` (L) need room (#36).
#: F holds `Manual price 2026-12-31` in place of today's change (#301).
WIDTHS_EN = {"K": 22, "L": 11, "F": 30}


def build(ctx: Build) -> None:
    ws = ctx[Sheet.HOLDINGS_VIEW]
    ui = Ui(ws)
    style.paint(ws, 70, 20)
    widths = [2, 18, 14, 10, 14, 27, 12, 12, 12, 12, 13, 9, 14, 14, 16, 28, 2, 8]
    style.widths(ws, style.changed(widths, WIDTHS_EN) if english() else widths)
    first = layout.HV_HELD.first_row
    ui.bar(t["bar"], t["bar_right"], c2=BY_ACCOUNT)
    ui.kpi(
        "B",
        "B",
        t["count"],
        f'=COUNTIF({hc(Hold.QTY)},">0")',
        "0",
        f'="{t["count_sub"]}"',
        color=ACCENT,
        size=17,
    )
    ui.kpi(
        "C",
        "D",
        t["value"],
        f"={STOCK}",
        F_KRW,
        f'="{t["base_is"]}"&{layout.BASE.ref()}',
    )
    ui.kpi("E", "F", t["cost"], f"={COST}", F_KRW, f'="{t["cost_sub"]}"')
    ui.kpi(
        "G",
        "H",
        t["pl"],
        f"={STOCK}-{COST}",
        SIGNED_0,
        f'=IF({COST}=0,"",({STOCK}-{COST})/{COST})',
        t["pl_fmt"],
        colored=True,
    )
    ui.kpi(
        "I",
        "J",
        t["today"],
        f"=SUM({hc(Hold.TODAY_KRW)})",
        SIGNED_0,
        f'="{t["today_sub"]}"',
        colored=True,
    )
    ui.kpi(
        "K",
        "L",
        t["largest"],
        f"=B{first}",
        None,
        f'=IF(N(C{first})=0,"",C{first}/{STOCK})',
        t["largest_fmt"],
        size=12,
    )
    ui.kpi("M", "N", t["locked"], f"=SUM({tc(Tx.REALIZED_KRW)})+SUM({tc(Tx.INCOME_KRW)})",
           SIGNED_0, f'="{t["locked_sub"]}"', colored=True)  # fmt: skip
    updown(ws, "G5")
    _short(ui)
    _held(ui)
    _closed(ui)


def _short(ui: Ui) -> None:
    """One line under the cards naming the codes sold beyond what was bought, which the
    table below and the count leave out, then those whose currency is unknown, left out of
    every total (#38); empty when there are none."""
    t = SHORT
    line = (f'={short.line(t["view"], t["view_end"], t["more"], t["more_end"])}'
            f'&{short.line(t["unknown"], t["unknown_end"], t["more"], t["more_end"],
                           unknown=True)}')  # fmt: skip
    ui.span("B6:N6", size=9, color=ALERT, bold=True, value=line)
    ui.ws.row_dimensions[6].height = 18


def account_quantity(code: str, account: str) -> str:
    """The shares of `code` an account holds: its trades' changes, plus what transfers
    brought it, less what they sent away, less what corporate actions took from the code as
    the old one (#75). The check sheet reads it too."""
    of_code, moved, old_code = f"{tc(Tx.CODE)},{code}", tc(Tx.MOVED_QTY), tc(Tx.CODE2)
    return (f"SUMIFS({tc(Tx.QTY_CHANGE)},{of_code},{tc(Tx.ACCOUNT)},{account})"
            f"+SUMIFS({moved},{of_code},{tc(Tx.MOVED_TO)},{account})"
            f"-SUMIFS({moved},{of_code},{tc(Tx.ACCOUNT)},{account})"
            f"+SUMIFS({tc(Tx.CHANGE2)},{old_code},{code},{tc(Tx.ACCOUNT)},{account})")  # fmt: skip


def _by_account(code: str) -> str:
    """Where a code's shares are, as `General 30 · ISA 10`, in the account list's order and
    without the accounts that hold none (#75, decided 2026-12-07): the position stays one per
    code. An account that sold more than it bought shows below zero, as the rows say. Empty
    while the file names only one account, whether the names are words or numbers."""
    accounts = layout.column_area(layout.ACCOUNT_LIST, layout.ACCOUNT_LIST.first_col)
    # ROUNDed: sales to the last fraction of a share leave none, not a floating remainder.
    one = f'IF(a="","",LET(q,ROUND({account_quantity(code, "a")},8),IF(q=0,"",a&" "&q)))'
    return (f'IF(SUMPRODUCT(({accounts}<>"")*1)<2,"",'
            f'TEXTJOIN(" · ",TRUE,MAP({accounts},LAMBDA(a,{one}))))')  # fmt: skip


def _mark(pick: Callable[[str], str]) -> str:
    """Beside a price that is not a live quote, what it is (#301, decided 2026-12-10): "Manual
    price" with the settings sheet's date for it when that is a date, or "Saved price", the
    app's words (#173); else today's change. Such a row has no change from Google."""
    date = f"INDEX({layout.settings(Set.PRICE_DATE)},{pick(Hold.SET_ROW)})"
    day = f'LET(d,IFERROR({date},""),IF(ISNUMBER(d)," "&TEXT(d,"yyyy-mm-dd"),""))'
    return (f'IF({pick(Hold.MANUAL)}<>"","{t["manual"]}"&{day},'
            f'IF({pick(Hold.USING_SAVED)}=1,"{t["saved"]}",{pick(Hold.CHANGE)}))')  # fmt: skip


def _held(ui: Ui) -> None:
    first, last = layout.HV_HELD.first_row, layout.HV_HELD.last_row
    ui.section(first - 2, t["held"], "B", BY_ACCOUNT)
    ui.head(first - 1, list(HOLDINGS_VIEW_HEADS.items()))
    ui.cell(f"{HELPER}{first - 1}", t["helper"], size=8, color=BG, align="center")
    biggest_pl = f"MAX(MAX($E${first}:$E${last}),-MIN($E${first}:$E${last}),1)"
    spark = {k: layout.SPARK[k].ref() for k in ("muted", "acc", "up", "down", "line")}
    for k in range(1, last - first + 2):
        r = first + k - 1
        off = f"${HELPER}{r}=0"

        def pick(col: str, r: int = r) -> str:
            return f"INDEX({hc(col)},${HELPER}{r})"

        # Which holdings row is the k-th largest held code.
        ui.cell(f"{HELPER}{r}", f"=IFERROR(MATCH({k},{hc(Hold.HELD_ORDER)},0),0)", "0", size=8,
                color=BG, align="center")  # fmt: skip
        # What says how a holding is doing first (#347): value, return, gain, today.
        ui.td(f"B{r}", f'=IF({off},"",{pick(Hold.NAME)})', bold=True)
        ui.td(f"C{r}", f'=IF({off},"",{pick(Hold.VALUE_KRW)})', F_KRW, align="right", bold=True)
        ui.td(f"D{r}", f'=IF({off},"",{pick(Hold.RET_KRW)})', SIGNED_PCT, align="right")
        ui.td(f"E{r}", f'=IF({off},"",{pick(Hold.PL_KRW)})', SIGNED, align="right")
        ui.td(f"F{r}", f'=IF({off},"",{_mark(pick)})', SIGNED_PCT, align="right")
        share = f"SPARKLINE(N(C{r})/MAX($C${first}:$C${last},1),{spark['acc']})"
        ui.td(f"G{r}", f'=IF({off},"",IFERROR({share},""))')
        ui.td(
            f"H{r}",
            f"=IFERROR(IF(N(E{r})>0,SPARKLINE(E{r}/{biggest_pl},{spark['up']}),"
            f'IF(N(E{r})<0,SPARKLINE(-E{r}/{biggest_pl},{spark["down"]}),"")),"")',
        )
        ui.td(
            f"I{r}", f'=IF({off},"",IFERROR(SPARKLINE(N({pick(Hold.POS52)}),{spark["muted"]}),""))'
        )
        history = f'GOOGLEFINANCE({pick(Hold.QUOTE)},"price",TODAY()-90,TODAY())'
        ui.td(f"J{r}", f'=IF({off},"",IFERROR(SPARKLINE({history},{spark["line"]}),""))')
        ui.td(f"K{r}", f'=IF({off},"",{pick(Hold.CLASS)}&" · "&{pick(Hold.CUR)})', size=9,
              color=MUTED, align="center")  # fmt: skip
        ui.td(f"L{r}", f'=IF({off},"",{pick(Hold.QTY)})', F_QTY, align="right")
        ui.td(f"M{r}", f'=IF({off},"",{pick(Hold.AVG)})', F_PRICE, align="right", color=MUTED)
        ui.td(f"N{r}", f'=IF({off},"",{pick(Hold.COST_KRW)})', F_KRW, align="right")
        ui.td(f"O{r}", f'=IF({off},"",{pick(Hold.PRICE)})', F_PRICE, align="right")
        ui.td(f"{BY_ACCOUNT}{r}", f'=IF({off},"",{_by_account(pick(Hold.CODE))})', size=9,
              color=MUTED)  # fmt: skip
        ui.ws.row_dimensions[r].height = 22
    # The mark is muted words; only today's change, a number, is coloured as a rise or fall.
    f = f"F{first}"
    for rule, color in ((f"ISTEXT({f})", MUTED), (f"AND(ISNUMBER({f}),{f}>0)", UP),
                        (f"AND(ISNUMBER({f}),{f}<0)", DOWN)):  # fmt: skip
        ui.ws.conditional_formatting.add(f"{f}:F{last}", when(rule, Font(color=color)))
    updown(ui.ws, f"D{first}:E{last}")
    ui.span(f"B{last + 1}:{BY_ACCOUNT}{last + 1}", size=8, color=MUTED,
            value=t["held_note"].format(n=last - first + 1))  # fmt: skip


def _closed(ui: Ui) -> None:
    first, last = layout.HV_CLOSED.first_row, layout.HV_CLOSED.last_row
    ui.section(first - 2, t["closed"], "B", "N")
    ui.head(first - 1, list(HOLDINGS_VIEW_CLOSED_HEADS.items()))
    for k in range(1, last - first + 2):
        r = first + k - 1
        off = f"${HELPER}{r}=0"

        def pick(col: str, r: int = r) -> str:
            return f"INDEX({hc(col)},${HELPER}{r})"

        ui.cell(f"{HELPER}{r}", f"=IFERROR(MATCH({k},{hc(Hold.CLOSED_ORDER)},0),0)", "0", size=8,
                color=BG, align="center")  # fmt: skip
        ui.td(f"B{r}", f'=IF({off},"",{pick(Hold.NAME)})', bold=True)
        ui.span(f"C{r}:D{r}", value=f'=IF({off},"",{pick(Hold.REALIZED)})', fmt=SIGNED,
                align="right", border=UNDER)  # fmt: skip
        ui.span(f"E{r}:F{r}", value=f'=IF({off},"",{pick(Hold.DIV)})', fmt=F_KRW, align="right",
                border=UNDER)  # fmt: skip
        ui.span(f"G{r}:H{r}", value=f'=IF({off},"",N(C{r})+N(E{r}))', fmt=SIGNED, align="right",
                border=UNDER, bold=True)  # fmt: skip
        ui.span(f"I{r}:N{r}", border=UNDER)
    updown(ui.ws, f"C{first}:C{last}")
    updown(ui.ws, f"G{first}:G{last}")
