"""The performance sheet ("성과"): what went in against what there is now.

Everything is calculated from the trades except the asset record at the
bottom, whose day, total and net deposits the record script writes (or a
person); the sheet computes each period's return, the time-weighted index and
the drawdown from them. The core values the cards show live on the lists sheet.
"""

from __future__ import annotations

from ...trades import Kind
from .. import layout, style
from ..context import Build
from ..labels import (
    PERFORMANCE,
    PERFORMANCE_FLOWS,
    PERFORMANCE_RECORD_HEADS,
    Sheet,
    english,
    sheet_name,
)  # fmt: skip
from ..layout import Hold, Rec, Tx
from ..refs import sheet
from ..style import ACCENT, F_KRW, MUTED, TEXT, UNDER, updown
from ..ui import Ui

t = PERFORMANCE
tc, hc = layout.trades, layout.holdings
SIGNED = '+#,##0;-#,##0;"-"'
SIGNED_PCT = "+0.0%;-0.0%;0.0%"
FLOW_COLS = ("C:D", "E:F", "G:H", "I:J", "K:L", "M:N")
FIRST, LAST = layout.RECORD.first_row, layout.RECORD.last_row
#: In English, column B holds `FX gain (realized + FX cash)` whole, and the asset
#: record's heading row the three lines of `Total assets (KRW)` (#36).
NAME_WIDTH_EN, RECORD_HEAD_HEIGHT_EN = 32, 42


def build(ctx: Build) -> None:
    ws = ctx[Sheet.PERFORMANCE]
    ui = Ui(ws)
    style.paint(ws, 560, 16)
    style.widths(ws, [2, NAME_WIDTH_EN if english() else 24] + [13] * 12 + [2])
    _cards(ui)
    _parts(ui)
    _flows(ui)
    _best_and_worst(ui)
    _record(ui)


def _cards(ui: Ui) -> None:
    net_in, total, first_day = layout.NET_IN.ref(), layout.TOTAL.ref(), layout.FIRST_DAY.ref()
    since = (f'=IF({first_day}="","",TEXT({first_day},"yyyy-mm-dd")&"{t["since"]}"&'
             f'(TODAY()-{first_day})&"{t["days"]}")')  # fmt: skip
    mdd = layout.MAX_DRAWDOWN.ref()
    ui.bar(t["bar"], t["bar_right"])
    ui.kpi("B", "B", t["net_in"], f"={net_in}", F_KRW, since, size=17)
    ui.kpi(
        "C",
        "D",
        t["now"],
        f"={total}",
        F_KRW,
        f'="{t["base_is"]}"&{layout.BASE.ref()}',
        color=ACCENT,
    )
    ui.kpi(
        "E",
        "F",
        t["made"],
        "=C4-B4",
        "+#,##0;-#,##0;0",
        '=IF(B4<=0,"",E4/B4)',
        t["made_fmt"],
        colored=True,
    )
    ui.kpi(
        "G",
        "H",
        t["xirr"],
        f"={layout.XIRR.ref()}",
        SIGNED_PCT,
        layout.xirr_caption(t["xirr_short"], t["xirr_sub"]),
        colored=True,
    )
    ui.kpi(
        "I", "J", t["twr"], f"={layout.TWR.ref()}", SIGNED_PCT, f'="{t["twr_sub"]}"', colored=True
    )
    ui.kpi(
        "K",
        "L",
        t["bench"],
        f"={layout.BENCH_CHANGE.ref()}",
        SIGNED_PCT,
        f'={layout.BENCH_NAME.ref()}&IF({layout.BENCH_NOTE.ref()}="","",'
        f'" · "&{layout.BENCH_NOTE.ref()})',
        colored=True,
    )
    ui.kpi("M", "N", t["from_peak"], f"={layout.FROM_PEAK.ref()}", SIGNED_PCT,
           f'=IF({mdd}="","{t["mdd_wait"]}","{t["mdd"]}"&TEXT({mdd},"+0.0%;-0.0%;0.0%"))',
           colored=True)  # fmt: skip
    updown(ui.ws, "E5")


def _parts(ui: Ui) -> None:
    """Where the money came from, beside the asset record's two charts."""
    ui.section(7, t["parts"], "B", "H")
    ui.section(7, t["charts"], "J", "N")
    ui.head(8, [("B", t["item"]), ("C:D", t["amount"]), ("E", t["share"]), ("F", t["loss"]),
                ("G:H", t["gain"])])  # fmt: skip
    parts = ((t["unrealized"], f"=SUM({hc(Hold.VALUE_KRW)})-SUM({hc(Hold.COST_KRW)})"),
             (t["realized"], f"=SUM({tc(Tx.REALIZED_KRW)})"),
             (t["income"], f"=SUM({tc(Tx.INCOME_KRW)})"),
             (t["fx_gain"], f"=SUM({tc(Tx.FX_GAIN)})+{layout.FX_GAIN_OPEN.ref()}"))  # fmt: skip
    biggest = "MAX(MAX($C$9:$C$12),-MIN($C$9:$C$12),1)"
    down_rtl, up = layout.SPARK["down_rtl"].ref(), layout.SPARK["up"].ref()
    for i, (label, formula) in enumerate(parts):
        r = 9 + i
        ui.td(f"B{r}", label)
        ui.span(f"C{r}:D{r}", value=formula, fmt=SIGNED, bold=True, align="right", border=UNDER)
        ui.td(f"E{r}", f'=IF(SUM($C$9:$C$12)=0,"",C{r}/SUM($C$9:$C$12))', '0%;-0%;"-"', size=9,
              color=MUTED, align="right")  # fmt: skip
        ui.td(f"F{r}", f'=IFERROR(IF(C{r}<0,SPARKLINE(-C{r}/{biggest},{down_rtl}),""),"")')
        ui.span(f"G{r}:H{r}", value=f'=IFERROR(IF(C{r}>0,SPARKLINE(C{r}/{biggest},{up}),""),"")',
                border=UNDER)  # fmt: skip
    ui.td("B13", t["sum"], bold=True, color=ACCENT)
    ui.span("C13:D13", value="=SUM(C9:C12)", fmt=SIGNED, bold=True, align="right", border=UNDER,
            color=ACCENT)  # fmt: skip
    for c in "EFGH":
        ui.td(f"{c}13")
    updown(ui.ws, "C9:C13")

    def column(col: str) -> str:
        return f"${col}${FIRST}:${col}${LAST}"

    def chart(col: str, option: str) -> str:
        rows = column(col)
        shown = f"${col}${FIRST}:INDEX({rows},COUNT({rows}))"
        spark = f"SPARKLINE({shown},{layout.SPARK[option].ref()})"
        return f'=IF(COUNT({column(Rec.TOTAL)})>=2,IFERROR({spark},""),"")'

    ui.span("J8:N8", value=t["total_chart"], size=9, color=MUTED, bold=True)
    ui.span("J9:N10", border=UNDER, value=chart(Rec.TOTAL, "line"))
    ui.span("J11:N11", value=t["drawdown_chart"], size=9, color=MUTED, bold=True)
    ui.span("J12:N13", border=UNDER, value=chart(Rec.DRAWDOWN, "col"))
    ui.ws.row_dimensions[14].height = 10


def _flow_cells(ui: Ui, r: int, key_range: str | None, key: str | None) -> None:
    """Net deposits, buys, sells, realised gain, income and FX gain on one row, for the
    rows whose `key_range` equals `key`; with no key, over all time."""
    net_krw, kind = tc(Tx.NET_KRW), tc(Tx.KIND)
    k = f",{key_range},{key}" if key_range else ""
    blank = f'{key}=""' if key_range else "FALSE"

    def by(kind_: Kind) -> str:
        return f'SUMIFS({net_krw},{kind},"{kind_.value}"{k})'

    def total(col: str) -> str:
        return f"SUMIFS({tc(col)}{k})" if key_range else f"SUM({tc(col)})"

    net_in = f"{by(Kind.DEPOSIT)}-{by(Kind.WITHDRAWAL)}"
    if key_range == tc(Tx.ACCOUNT):
        # An account also puts in what a transfer brings it and takes out what one sends
        # away (#75, decided 2026-12-07); over all accounts the two cancel.
        moved = tc(Tx.MOVED_KRW)
        net_in += f"+SUMIFS({moved},{tc(Tx.MOVED_TO)},{key})-SUMIFS({moved}{k})"
    items = (net_in, by(Kind.BUY), by(Kind.SELL),
             total(Tx.REALIZED_KRW), total(Tx.INCOME_KRW), total(Tx.FX_GAIN))  # fmt: skip
    for rng, item, signed in zip(FLOW_COLS, items, (0, 0, 0, 1, 0, 1), strict=True):
        a, b = rng.split(":")
        ui.span(f"{a}{r}:{b}{r}", value=f'=IF({blank},"",{item})', fmt=SIGNED if signed else F_KRW,
                align="right", border=UNDER)  # fmt: skip


def _flows(ui: Ui) -> None:
    heads = list(zip(FLOW_COLS, PERFORMANCE_FLOWS, strict=True))
    ui.section(15, t["by_year"])
    ui.head(16, [("B", t["year"]), *heads])
    for i in range(5):
        r = 17 + i
        ui.td(f"B{r}", f"=YEAR(TODAY())-{4 - i}", "0", bold=True, align="center",
              color=ACCENT if i == 4 else TEXT)  # fmt: skip
        _flow_cells(ui, r, tc(Tx.YEAR), f"$B{r}")
    ui.td("B22", t["all_time"], bold=True, align="center", color=ACCENT)
    _flow_cells(ui, 22, None, None)
    updown(ui.ws, "I17:J22")
    updown(ui.ws, "M17:N22")
    ui.ws.row_dimensions[23].height = 10
    ui.section(24, t["by_account"])
    ui.head(25, [("B", t["account"]), *heads])
    accounts = layout.ACCOUNT_LIST
    lists = sheet(sheet_name(Sheet.LISTS))
    for i in range(accounts.rows):
        r = 26 + i
        listed = f"{lists}{accounts.first_col}{accounts.first_row + i}"
        ui.td(f"B{r}", f'=IF({listed}="","",{listed})', bold=True)
        _flow_cells(ui, r, tc(Tx.ACCOUNT), f"$B{r}")
    updown(ui.ws, "I26:J35")
    updown(ui.ws, "M26:N35")
    ui.ws.row_dimensions[36].height = 10


def _best_and_worst(ui: Ui) -> None:
    """The five codes that made most and the five that made least, by total gain."""
    ui.section(37, t["best"], "B", "H")
    ui.section(37, t["worst"], "J", "N")
    ui.head(38, [("B", t["code"]), ("C:D", t["total_pl"]), ("E:H", ""), ("J:K", t["code"]),
                 ("L", t["total_pl"]), ("M:N", "")])  # fmt: skip
    rank, name, pl = hc(Hold.PL_RANK), hc(Hold.NAME), hc(Hold.TOTAL_PL)
    count = f"MAX({rank})"
    biggest = "MAX(MAX($C$39:$C$43),-MIN($L$39:$L$43),1)"
    up, down = layout.SPARK["up"].ref(), layout.SPARK["down"].ref()

    def bar(c: str) -> str:
        return (f"=IFERROR(IF(N({c})>0,SPARKLINE({c}/{biggest},{up}),"
                f'IF(N({c})<0,SPARKLINE(-{c}/{biggest},{down}),"")),"")')  # fmt: skip

    for k in range(1, 6):
        r = 38 + k
        best = f"IFERROR(MATCH({k},{rank},0),0)"
        # A code already among the top five is not listed again at the bottom.
        worst = f"IF({count}-{k}+1<=5,0,IFERROR(MATCH({count}-{k}+1,{rank},0),0))"
        ui.td(f"B{r}", f'=IF({best}=0,"",INDEX({name},{best}))', bold=True)
        ui.span(f"C{r}:D{r}", value=f'=IF({best}=0,"",INDEX({pl},{best}))', fmt=SIGNED,
                align="right", border=UNDER)  # fmt: skip
        ui.span(f"E{r}:H{r}", border=UNDER, value=bar(f"C{r}"))
        ui.span(f"J{r}:K{r}", value=f'=IF({worst}=0,"",INDEX({name},{worst}))', bold=True,
                border=UNDER)  # fmt: skip
        ui.td(f"L{r}", f'=IF({worst}=0,"",INDEX({pl},{worst}))', SIGNED, align="right")
        ui.span(f"M{r}:N{r}", border=UNDER, value=bar(f"L{r}"))
    updown(ui.ws, "C39:C43")
    updown(ui.ws, "L39:L43")
    ui.ws.row_dimensions[44].height = 10


def _record(ui: Ui) -> None:
    """One row a day. The script writes day, total and net deposits; a person may too."""
    ui.section(FIRST - 2, t["record"])
    ui.head(FIRST - 1, list(PERFORMANCE_RECORD_HEADS.items()))
    if english():
        ui.ws.row_dimensions[FIRST - 1].height = RECORD_HEAD_HEIGHT_EN
    r_ = Rec
    for p in range(FIRST, LAST + 1):
        ui.td(f"{r_.DAY}{p}", None, "yyyy-mm-dd", align="center")
        ui.td(f"{r_.TOTAL}{p}", None, F_KRW, align="right")
        ui.td(f"{r_.NET_IN}{p}", None, F_KRW, align="right")
        total, net_in = f"{r_.TOTAL}{p}", f"{r_.NET_IN}{p}"
        ui.td(f"{r_.GAIN}{p}", f'=IF(OR({r_.DAY}{p}="",{total}=""),"",{total}-N({net_in}))',
              SIGNED, align="right")  # fmt: skip
        # The period's return is the change in assets less the money put in or taken out
        # meanwhile; chaining them gives the index (the time-weighted return).
        before, net_before = f"{r_.TOTAL}{p - 1}", f"{r_.NET_IN}{p - 1}"
        period = ("" if p == FIRST else
                  f'=IF(OR({total}="",{before}=""),"",IF({before}<=0,"",'
                  f"({total}-(N({net_in})-N({net_before})))/{before}-1))")  # fmt: skip
        ui.td(f"{r_.PERIOD}{p}", period, "+0.00%;-0.00%;0.00%", size=9, color=MUTED,
              align="right")  # fmt: skip
        index, prev_index = f"{r_.INDEX}{p}", f"{r_.INDEX}{p - 1}"
        chained = f"IF(N({prev_index})=0,1,{prev_index})*(1+N({r_.PERIOD}{p}))"
        ui.td(index, f'=IF({total}="","",{chained})',
              "0.0000", size=9, color=MUTED, align="right")  # fmt: skip
        ui.td(f"{r_.PEAK}{p}", f'=IF({index}="","",MAX(N({r_.PEAK}{p - 1}),{index}))', "0.0000",
              size=9, color=MUTED, align="right")  # fmt: skip
        ui.td(f"{r_.DRAWDOWN}{p}", f'=IF({index}="","",{index}/{r_.PEAK}{p}-1)', SIGNED_PCT,
              size=9, align="right")  # fmt: skip
        ui.td(f"{r_.MEMO}{p}")
    updown(ui.ws, f"{r_.GAIN}{FIRST}:{r_.GAIN}{LAST}")
    updown(ui.ws, f"{r_.DRAWDOWN}{FIRST}:{r_.DRAWDOWN}{LAST}")
