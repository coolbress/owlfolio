"""The rebalance sheet ("리밸런싱"): today's weights against the targets.

Nothing is written here: the targets are the input sheet's ticker table and
the next contribution its settings. Two ways to reach the targets are shown,
selling and buying at today's total, or putting only new money where it falls
short.
"""

from __future__ import annotations

from openpyxl.styles import Font

from .. import layout
from ..context import Build
from ..labels import (
    REBALANCE,
    REBALANCE_CLASS_HEADS,
    REBALANCE_CODE_HEADS,
    Sheet,
    english,
    sheet_name,
)
from ..layout import Hold
from ..refs import sheet, text
from ..style import (
    ACCENT,
    ALERT,
    AMOUNT,
    BG,
    F_KRW,
    MUTED,
    TRADE_CALL,
    UNDER,
    cell_is,
    changed,
    paint,
    when,
    widths,
)  # fmt: skip
from ..ui import Ui

FIRST, LAST = layout.RB_VERDICT.first_row, layout.RB_VERDICT.last_row
SHOWN = layout.RB_VERDICT.rows  # codes held or given a target, in the ticker table's order
VERDICT = layout.RB_VERDICT.first_col  # buy, sell or keep, per code, as words
PICK = "Q"  # the holdings row of the code on this row, 0 for none (#299)
CLASS_ROWS = 10  # asset classes listed, then one row for cash
SIGNED = '+#,##0;-#,##0;"-"'
PP = '+0.0%;-0.0%;"-"'
#: In English, the code table's asset class (C23 down) needs `Foreign stocks` whole (#36).
WIDTHS_EN = {"C": 16}


def build(ctx: Build) -> None:
    ws, t = ctx[Sheet.REBALANCE], REBALANCE
    ui = Ui(ws)
    paint(ws, 80, 18)
    # Nothing frozen: the code table's heading is at row 22, too far down (#302).
    ws.freeze_panes = None
    sizes = [2, 24] + [12] * 12 + [2, 12, 12]
    widths(ws, changed(sizes, WIDTHS_EN) if english() else sizes)
    total = layout.TOTAL_KRW.ref()
    new = f"N({layout.CONTRIBUTION.ref()})"
    tol = f"${layout.RB_TOLERANCE.col}${layout.RB_TOLERANCE.row}"  # the tolerance card's value
    stock = f"SUM({layout.holdings(Hold.VALUE_KRW)})"
    # Every code's, not the table's 50 rows (#299).
    targets, gaps = layout.holdings(Hold.TARGET), layout.holdings(Hold.RB_GAP)
    dists = layout.holdings(Hold.RB_DIST)
    furthest = f"MATCH(MAX({dists}),{dists},0)"
    ui.bar(t["bar"], t["bar_right"])
    ui.kpi(
        "B",
        "B",
        t["target_sum"],
        f"=SUM({targets})",
        "0.0%",
        f'=IF(SUM({targets})>1.0005,"{t["over_100"]}","")',
        color=ACCENT,
        size=17,
    )
    ui.kpi("C", "D", t["left"], f"=MAX(0,1-SUM({targets}))", "0.0%", f'="{t["left_sub"]}"')
    ui.kpi(
        "E",
        "F",
        t["cash_now"],
        f"=IF({total}=0,0,({total}-{stock})/{total})",
        "0.0%",
        f'="{t["cash_now_sub"]}"',
    )
    ui.kpi(
        "G",
        "H",
        t["furthest"],
        f'=IF(MAX({dists})=0,"",INDEX({layout.holdings(Hold.NAME)},{furthest}))',
        None,
        f'=IF(MAX({dists})=0,"",INDEX({gaps},{furthest}))',
        t["furthest_fmt"],
        size=12,
    )
    ui.kpi(
        "I",
        "J",
        t["to_buy"],
        f'=-SUMIF({gaps},"<0")*{total}',
        F_KRW,
        f'="{t["to_sell"]}"&TEXT(SUMIF({gaps},">0")*{total},"{AMOUNT}")',
    )
    ui.kpi(
        "K",
        "L",
        t["new_money"],
        f"={new}",
        F_KRW,
        f'=IF({new}<=0,"{t["new_money_none"]}","{t["new_money_use"]}")',
    )
    ui.kpi("M", "N", t["tolerance"], 0.01, "0.0%", f'="{t["tolerance_sub"]}"')  # fmt: skip
    ws.conditional_formatting.add(
        layout.RB_TARGET_SUM.a1, cell_is("greaterThan", "1.0005", Font(color=ALERT, bold=True))
    )
    _by_class(ui, total, tol, targets)
    _by_code(ui, total, new, tol)


def _by_class(ui: Ui, total: str, tol: str, targets: str) -> None:
    t = REBALANCE
    held_value, held_class = layout.holdings(Hold.VALUE_KRW), layout.holdings(Hold.CLASS)
    classes = sheet(sheet_name(layout.CLASS_LIST.on))
    ui.section(7, t["by_class"])
    ui.head(8, list(REBALANCE_CLASS_HEADS.items()))
    for i in range(CLASS_ROWS + 1):
        r = 9 + i
        if i < CLASS_ROWS:
            listed = f"{classes}{layout.CLASS_LIST.col}{layout.CLASS_LIST.row + i}"
            ui.td(f"B{r}", f'=IF({listed}="","",{listed})', bold=True)
            ui.td(f"C{r}", f'=IF(B{r}="","",IF({total}=0,0,SUMIFS({held_value},{held_class},'
                           f"B{r})/{total}))", "0.0%", align="right")  # fmt: skip
            ui.td(f"D{r}", f'=IF(B{r}="","",SUMIFS({targets},{held_class},B{r}))', "0.0%",
                  align="right")  # fmt: skip
        else:
            ui.td(f"B{r}", t["cash"], bold=True)
            ui.td(f"C{r}", "=E4", "0.0%", align="right")
            ui.td(f"D{r}", "=C4", "0.0%", align="right")
        ui.td(f"E{r}", f'=IF(B{r}="","",C{r}-D{r})', PP, align="right")
        ui.span(
            f"F{r}:I{r}", value=ui.spark(f"N(C{r})/MAX($C$9:$D$19,0.0001)", "acc"), border=UNDER
        )
        ui.span(
            f"J{r}:M{r}", value=ui.spark(f"N(D{r})/MAX($C$9:$D$19,0.0001)", "goal"), border=UNDER
        )
        verdict = (
            f'=IF(OR(B{r}="",SUM({targets})=0),"",IF(ABS(E{r})<={tol},"{t["keep"]}",'
            f'IF(E{r}<0,"{t["short"]}","{t["over"]}")))'
        )
        ui.td(f"N{r}", verdict, align="center", size=9, color=MUTED)  # fmt: skip
    ui.ws.row_dimensions[20].height = 10


def _by_code(ui: Ui, total: str, new: str, tol: str) -> None:
    t = REBALANCE
    ui.section(21, t["by_code"])
    ui.head(22, list(REBALANCE_CODE_HEADS.items()))
    need = f"SUM({layout.holdings(Hold.RB_NEED)})"  # every code's, in the table or not
    for r in range(FIRST, LAST + 1):

        def pick(col: str, r: int = r) -> str:
            return f"INDEX({layout.holdings(col)},${PICK}{r})"

        # The holdings row of the (r - FIRST + 1)-th code held or given a target.
        order = layout.holdings(Hold.RB_ORDER)
        ui.cell(f"{PICK}{r}", f"=IFERROR(MATCH({r - FIRST + 1},{order},0),0)", "0", size=8,
                color=BG)  # fmt: skip
        empty = f"${PICK}{r}=0"
        off = f'OR({empty},F{r}="")'
        px = f"({pick(Hold.PRICE)}*{pick(Hold.RATE)})"  # one share in won
        ui.td(f"B{r}", f'=IF({empty},"",{pick(Hold.NAME)})', bold=True)
        ui.td(f"C{r}", f'=IF({empty},"",{pick(Hold.CLASS)})', size=9, color=MUTED, align="center")
        ui.td(f"D{r}", f'=IF({empty},"",{pick(Hold.VALUE_KRW)})', F_KRW, align="right")
        ui.td(f"E{r}", f'=IF({empty},"",IF({total}=0,0,D{r}/{total}))', "0.0%", align="right")
        target = pick(Hold.TARGET)  # the code's target, looked up by code
        # A copy of the code's target, so in the calculated cells' colour: blue is for the
        # cells a person types, on the input and settings sheets (#47).
        ui.td(f"F{r}", f'=IF(OR({empty},{target}=""),"",{target})', "0.0%", align="right")
        bound = f"MAX($E${FIRST}:$F${LAST},0.0001)"
        acc, goal = layout.SPARK["acc"].ref(), layout.SPARK["goal"].ref()
        ui.td(f"G{r}", f'=IF({empty},"",IFERROR(SPARKLINE(N(E{r})/{bound},{acc}),""))')
        ui.td(f"H{r}", f'=IF({off},"",IFERROR(SPARKLINE(N(F{r})/{bound},{goal}),""))')
        # The gap and the need are the holdings sheet's, which the totals above sum (#299).
        ui.td(f"I{r}", f'=IF({off},"",{pick(Hold.RB_GAP)})', PP, align="right")
        side = f'IF(ABS(I{r})<={tol},"{t["keep"]}",IF(I{r}<0,"{t["buy"]}","{t["sell"]}"))'
        # Dim by itself ("keep"); the rules below light up a buy or a sell.
        ui.td(f"{VERDICT}{r}", f'=IF({off},"",{side})', align="center", color=MUTED)
        ui.td(f"K{r}", f'=IF({off},"",(F{r}-E{r})*{total})', SIGNED, align="right")
        ui.td(f"L{r}", f'=IF({off},"",IF({px}=0,"",K{r}/{px}))', '+#,##0.0;-#,##0.0;"-"',
              size=9, align="right")  # fmt: skip
        ui.td(f"M{r}", f'=IF(OR({off},{new}<=0),"",IF({need}=0,0,P{r}*MIN(1,{new}/{need})))',
              F_KRW, align="right", bold=True)  # fmt: skip
        ui.td(f"N{r}", f'=IF(OR({off},{new}<=0),"",IF({px}=0,"",M{r}/{px}))',
              '#,##0.0;-#,##0.0;"-"', size=9, color=MUTED, align="right")  # fmt: skip
        # What each code lacks of its target at the total plus the new money; the new
        # money is shared in proportion to it.
        ui.cell(f"P{r}", f"=IF({off},0,{pick(Hold.RB_NEED)})", F_KRW, size=8, color=BG)
    # A buy or a sell, read from the gap rather than from the verdict's word.
    gap = f"${layout.RB_GAP.first_col}{layout.RB_GAP.first_row}"
    rule = when(f"AND(ISNUMBER({gap}),ABS({gap})>N({tol}))", Font(color=TRADE_CALL, bold=True))
    ui.ws.conditional_formatting.add(layout.RB_VERDICT.a1, rule)
    foot = layout.RB_LAST_ROW
    # How many codes held or given a target are past the table, only when some are (#299).
    n = f"MAX({layout.holdings(Hold.RB_ORDER)})"
    left_out = f'IF({n}>{SHOWN},{n}-{SHOWN}&"{t["left_out"]}","")'
    ui.span(f"B{foot}:N{foot}", size=8, color=MUTED,
            value=f'={left_out}&"{t["footer"].format(n=SHOWN)}"')  # fmt: skip
    # A conditional format reaches another sheet only through INDIRECT.
    order = text(layout.column_area(layout.HOLDING_READ, Hold.RB_ORDER))
    over = f'MAX(INDIRECT("{order}"))>{SHOWN}'
    ui.ws.conditional_formatting.add(f"B{foot}", when(over, Font(color=ALERT)))
