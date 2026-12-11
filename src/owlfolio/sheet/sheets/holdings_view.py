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
from ..style import (
    ACCENT,
    ALERT,
    AMOUNT,
    BG,
    DOWN,
    F_KRW,
    F_PRICE,
    F_QTY,
    MUTED,
    PANEL,
    UP,
    fill,
    updown,
    when,
)
from ..ui import Ui

t = HOLDINGS_VIEW
tc, hc = layout.trades, layout.holdings
SIGNED = '+#,##0;-#,##0;"-"'
SIGNED_PCT = '+0.0%;-0.0%;"-"'
SIGNED_0 = "+#,##0;-#,##0;0"
HELPER = "R"  # each row's holdings-sheet row, black on black (not hidden)
BY_ACCOUNT = "P"  # where a held code's shares are, one line of text (#75)
#: The rows above the table (#347): the title bar, the headings and the totals row are
#: frozen; the warning line is not.
HEAD, TOTAL, WARNING = 2, 3, 4
#: Each block row's role, black on black like the helper: held code, sold-out title, its
#: headings, sold-out code; 0 shows nothing. Rows 2 and 3 of the column hold the counts.
KIND, N_HELD, N_SOLD = "S", 2, 3
ROLE_HELD, ROLE_TITLE, ROLE_HEAD, ROLE_SOLD = 1, 2, 3, 4
HELD_ROWS, SOLD_ROWS = layout.HV_HELD_ROWS, layout.HV_SOLD_ROWS
CLOSED_HEADS = HOLDINGS_VIEW_CLOSED_HEADS
#: In English, `Foreign stocks · KRW` (K) and the heading `Quantity` (L) need room (#36).
#: F holds `Manual price 2026-12-31` in place of today's change (#301).
WIDTHS_EN = {"K": 22, "L": 11, "F": 30}


def build(ctx: Build) -> None:
    ws = ctx[Sheet.HOLDINGS_VIEW]
    ui = Ui(ws)
    style.paint(ws, 70, 20)
    widths = [2, 18, 14, 10, 14, 27, 12, 12, 12, 12, 13, 9, 14, 14, 16, 28, 2, 8, 8]
    style.widths(ws, style.changed(widths, WIDTHS_EN) if english() else widths)
    ui.bar(t["bar"], t["bar_right"], c2=BY_ACCOUNT)
    _held(ui)
    _totals(ui)
    _short(ui)
    ws.freeze_panes = f"A{WARNING}"  # the bar, headings and totals stay in view (#347)


def _totals(ui: Ui) -> None:
    """Under the headings, each column's total for the codes held (#347): the sums the
    cards made, of the holdings sheet, so a code past the table's rows still counts."""
    r = TOTAL
    count = f'COUNTIF({hc(Hold.QTY)},">0")'
    end, one = t["total_end"], t["total_end_one"]
    tail = f'"{end}"' if end == one else f'IF({count}=1,"{one}","{end}")'
    ui.td(f"B{r}", f'="{t["total"]}"&{count}&{tail}', bold=True)
    sums = {"C": (f"=SUM({hc(Hold.VALUE_KRW)})", F_KRW),
            "D": (f'=IF(N(N{r})=0,"",E{r}/N{r})', SIGNED_PCT),
            "E": (f"=C{r}-N{r}", SIGNED_0),
            "F": (f"=SUM({hc(Hold.TODAY_KRW)})", SIGNED_0),
            "N": (f"=SUM({hc(Hold.COST_KRW)})", F_KRW)}  # fmt: skip
    for col in "CDEFGHIJKLMNOP":  # every column under a heading but the name
        if col in sums:
            ui.td(f"{col}{r}", *sums[col], align="right", bold=True)
        else:
            ui.td(f"{col}{r}")
    updown(ui.ws, f"D{r}:F{r}")
    ui.ws.row_dimensions[r].height = 22


def _short(ui: Ui) -> None:
    """One line under the totals naming the codes sold beyond what was bought, which the
    table below and the count leave out, then those whose currency is unknown, left out of
    every total (#38); empty when there are none."""
    t = SHORT
    line = (f'={short.line(t["view"], t["view_end"], t["more"], t["more_end"])}'
            f'&{short.line(t["unknown"], t["unknown_end"], t["more"], t["more_end"],
                           unknown=True)}')  # fmt: skip
    ui.span(f"B{WARNING}:{BY_ACCOUNT}{WARNING}", size=9, color=ALERT, bold=True, value=line)
    ui.ws.row_dimensions[WARNING].height = 18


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


def _counts(ui: Ui) -> None:
    """How many held and sold-out codes the block shows, each capped at its rows."""
    for row, order, cap in ((N_HELD, Hold.HELD_ORDER, HELD_ROWS), (N_SOLD, Hold.CLOSED_ORDER,
                                                                    SOLD_ROWS)):  # fmt: skip
        ui.cell(f"{KIND}{row}", f'=MIN({cap},COUNTIF({hc(order)},">0"))', "0", size=8, color=BG,
                align="center")  # fmt: skip


def _role(k: int) -> str:
    """The k-th row's role in the block (#347): the held codes, a blank row, the sold-out
    title, its headings and the sold-out codes; 0 for a row that shows nothing."""
    n, c = f"${KIND}${N_HELD}", f"${KIND}${N_SOLD}"
    return (f"=IF({k}<={n},{ROLE_HELD},IF({c}=0,0,IF({k}={n}+1,0,IF({k}={n}+2,{ROLE_TITLE},"
            f"IF({k}={n}+3,{ROLE_HEAD},IF({k}<={n}+3+{c},{ROLE_SOLD},0))))))")  # fmt: skip


def _held(ui: Ui) -> None:
    """The held codes, largest first, then right under them the codes sold out, with their
    own title and headings (#347): every row of the block can be either, by its role."""
    first, last = layout.HV_BLOCK.first_row, layout.HV_BLOCK.last_row
    ui.head(HEAD, list(HOLDINGS_VIEW_HEADS.items()))
    ui.cell(f"{HELPER}{HEAD}", t["helper"], size=8, color=BG, align="center")
    _counts(ui)
    kinds = f"${KIND}${first}:${KIND}${last}"
    biggest_pl = (f"MAX(MAXIFS($E${first}:$E${last},{kinds},1),"
                  f"-MINIFS($E${first}:$E${last},{kinds},1),1)")  # fmt: skip
    spark = {k: layout.SPARK[k].ref() for k in ("muted", "acc", "up", "down", "line")}
    sold_heads = CLOSED_HEADS
    for k in range(1, last - first + 2):
        r = first + k - 1
        role = f"${KIND}{r}"
        off = f"{role}<>{ROLE_HELD}"

        def pick(col: str, r: int = r) -> str:
            return f"INDEX({hc(col)},${HELPER}{r})"

        def held_or(value: str, sold: str, head: str, role: str = role) -> str:
            return (f'=IF({role}={ROLE_HELD},{value},IF({role}={ROLE_SOLD},{sold},'
                    f'IF({role}={ROLE_HEAD},"{head}","")))')  # fmt: skip

        ui.cell(f"{KIND}{r}", _role(k), "0", size=8, color=BG, align="center")
        # Which holdings row the row shows: the k-th largest held code, or a sold-out one.
        ui.cell(f"{HELPER}{r}", f"=IF({role}={ROLE_HELD},IFERROR(MATCH({k},"
                f"{hc(Hold.HELD_ORDER)},0),0),IF({role}={ROLE_SOLD},IFERROR(MATCH({k}-"
                f"${KIND}${N_HELD}-3,{hc(Hold.CLOSED_ORDER)},0),0),0))", "0", size=8, color=BG,
                align="center")  # fmt: skip
        realized, div = pick(Hold.REALIZED), pick(Hold.DIV)
        # What says how a holding is doing first (#347): value, return, gain, today.
        name = f'IF(${HELPER}{r}=0,"",{pick(Hold.NAME)})'
        ui.td(f"B{r}", f'=IF({role}={ROLE_TITLE},"{t["closed"]}",IF({role}={ROLE_HEAD},'
              f'"{sold_heads["B"]}",{name}))', bold=True)  # fmt: skip
        ui.td(f"C{r}", held_or(pick(Hold.VALUE_KRW), f"N({realized})+N({div})", sold_heads["C"]),
              F_KRW, align="right", bold=True)  # fmt: skip
        ui.td(f"D{r}", f'=IF({off},"",{pick(Hold.RET_KRW)})', SIGNED_PCT, align="right")
        ui.td(f"E{r}", held_or(pick(Hold.PL_KRW), realized, sold_heads["E"]), SIGNED,
              align="right")  # fmt: skip
        dividends = f'IF(N({div})=0,"-",TEXT({div},"{AMOUNT}"))'
        ui.td(f"F{r}", held_or(_mark(pick), dividends, sold_heads["F"]), SIGNED_PCT,
              align="right")  # fmt: skip
        share = f"SPARKLINE(N(C{r})/MAX(MAXIFS($C${first}:$C${last},{kinds},1),1),{spark['acc']})"
        ui.td(f"G{r}", f'=IF({off},"",IFERROR({share},""))')
        ui.td(
            f"H{r}",
            f'=IF({off},"",IFERROR(IF(N(E{r})>0,SPARKLINE(E{r}/{biggest_pl},{spark["up"]}),'
            f'IF(N(E{r})<0,SPARKLINE(-E{r}/{biggest_pl},{spark["down"]}),"")),""))',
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
    _colours(ui, first, last)
    note = t["held_note"].format(n=HELD_ROWS) + t["closed_note"]
    ui.span(f"B{last + 1}:{BY_ACCOUNT}{last + 1}", size=8, color=MUTED, value=note)


def _colours(ui: Ui, first: int, last: int) -> None:
    """The sold-out title and headings take their look from the row's role, as the fixed
    ones did; then the signs. Google Sheets applies the first rule that holds, so the role
    rules come first and a heading is never red or blue (#347)."""
    k, add = f"${KIND}{first}", ui.ws.conditional_formatting.add
    add(f"B{first}:{BY_ACCOUNT}{last}", when(f"{k}={ROLE_TITLE}", Font(color=ACCENT, bold=True)))
    add(f"B{first}:{BY_ACCOUNT}{last}",
        when(f"{k}={ROLE_HEAD}", Font(color=MUTED, bold=True), fill(PANEL)))  # fmt: skip
    # The mark is muted words; only today's change, a number, is coloured as a rise or fall.
    # A sold-out row's dividends, words too, stay white.
    f = f"F{first}"
    for rule, color in ((f"AND({k}={ROLE_HELD},ISTEXT({f}))", MUTED),
                        (f"AND(ISNUMBER({f}),{f}>0)", UP),
                        (f"AND(ISNUMBER({f}),{f}<0)", DOWN)):  # fmt: skip
        add(f"{f}:F{last}", when(rule, Font(color=color)))
    updown(ui.ws, f"D{first}:E{last}")
    c = f"C{first}"
    for rule, color in ((f"AND({k}={ROLE_SOLD},{c}>0)", UP), (f"AND({k}={ROLE_SOLD},{c}<0)", DOWN)):
        add(f"{c}:C{last}", when(rule, Font(color=color)))
