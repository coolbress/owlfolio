"""The dividends sheet ("배당"): dividends and interest received, after tax, in won.

Everything comes from the input rows typed dividend or interest; nothing is
written here. Cards, a three-year month-by-month heat map, and the codes that
paid most, month by month over the last twelve months.
"""

from __future__ import annotations

from functools import partial

from openpyxl.utils import get_column_letter as col_of

from ...trades import Kind
from .. import layout, style
from ..context import Build
from ..labels import DIVIDENDS, Sheet, english
from ..layout import Hold, Tx
from ..refs import Later
from ..style import ACCENT, AMOUNT, BG, F_KRW, MUTED, TEXT, UNDER, updown
from ..ui import Ui

t = DIVIDENDS
tc, hc = layout.trades, layout.holdings
SINCE = '">="&EDATE(TODAY(),-12)'
HEAT_ZERO = '#,##0;-#,##0;"·"'
PCT2 = '0.00%;-0.00%;"-"'
SIGNED_PCT = "+0.0%;-0.0%;0.0%"
MONTH_COLS = [col_of(2 + m) for m in range(1, 13)]  # C to N
INCOME, DAY, KIND, CODE = (Later(partial(tc, c)) for c in (Tx.INCOME_KRW, Tx.DAY, Tx.KIND, Tx.CODE))
DIV, INT = Kind.DIVIDEND.value, Kind.INTEREST.value  # codes, as the trades sheet holds them
#: In English, the helper heading `Holding` / `row` needs a wider column W (#36).
WIDTHS_EN = {"W": 9}


def build(ctx: Build) -> None:
    ws = ctx[Sheet.DIVIDENDS]
    ui = Ui(ws, wrap=None)
    style.paint(ws, 40, 24)
    widths = [2, 24] + [9] * 12 + [13, 13, 10, 11, 8, 12, 14, 2, 6, 14]
    style.widths(ws, style.changed(widths, WIDTHS_EN) if english() else widths)
    for c in range(2, 22):
        ui.cell(f"{col_of(c)}1", bg=ACCENT)
    ui.cell("B1", t["bar"], size=11, color="000000", bold=True, bg=ACCENT)
    ui.cell("U1", t["bar_right"], size=9, color="000000", bold=True, bg=ACCENT, align="right")
    ws.row_dimensions[1].height = 24
    ws.row_dimensions[2].height = 8
    _cards(ui)
    _by_month(ui)
    _by_code(ui)


def _cards(ui: Ui) -> None:
    ytd = f'SUMIFS({INCOME},{DAY},">="&DATE(YEAR(TODAY()),1,1))'
    prev = (f'SUMIFS({INCOME},{DAY},">="&DATE(YEAR(TODAY())-1,1,1),'
            f'{DAY},"<="&EDATE(TODAY(),-12))')  # fmt: skip
    ttm = f"SUMIFS({INCOME},{DAY},{SINCE})"
    ttm_div = f'SUMIFS({INCOME},{KIND},"{DIV}",{DAY},{SINCE})'
    stock, cost = f"SUM({hc(Hold.VALUE_KRW)})", f"SUM({hc(Hold.COST_KRW)})"
    tax, received = f"SUM({tc(Tx.TAX)})", f"SUM({INCOME})"
    ytd_at, ttm_at = layout.DIV_YTD, layout.DIV_TTM  # the app reads these two
    cards = [
        (ytd_at.col, ytd_at.col, t["ytd"], f"={ytd}", F_KRW, f'="{t["ytd_sub"]}"', None, ACCENT),
        (ttm_at.col, "D", t["ttm"], f"={ttm}", F_KRW, f'="{t["ttm_sub"]}"', None, TEXT),
        ("E", "F", t["monthly"], f"={ttm_at.a1}/12", F_KRW, f'="{t["monthly_sub"]}"', None, TEXT),
        ("G", "H", t["vs_last"], f'=IF({prev}=0,"",{ytd_at.a1}/{prev}-1)', SIGNED_PCT,
         f'="{t["last_year"]}"&TEXT({prev},"{AMOUNT}")&"{t["won"]}"', None, TEXT),
        ("I", "J", t["yield"], f'=IF({stock}=0,"",{ttm_div}/{stock})', "0.00%",
         f'="{t["yield_sub"]}"', None, TEXT),
        ("K", "L", t["yield_cost"], f'=IF({cost}=0,"",{ttm_div}/{cost})', "0.00%",
         f'="{t["yield_cost_sub"]}"', None, TEXT),
        ("M", "N", t["all"], f"={received}", F_KRW, f'=COUNTIF({KIND},"{DIV}")&"{t["times"]}"',
         None, TEXT),
        ("O", "P", t["tax"], f"={tax}", F_KRW,
         f"=IF({tax}+{received}=0,0,{tax}/({tax}+{received}))", t["tax_fmt"], TEXT),
    ]  # fmt: skip
    for c1, c2, label, formula, fmt, sub, subfmt, color in cards:
        ui.kpi(c1, c2, label, formula, fmt, sub, subfmt, color, colored=c1 == "G",
               size=17 if c1 == c2 else 15)  # fmt: skip


def _month_heads(ui: Ui, row: int, after: list[tuple[str, str]], first: str) -> None:
    months = [(col, str(m)) for m, col in enumerate(MONTH_COLS, start=1)]
    ui.head(row, [("B", first), *months, *after])
    for m, col in enumerate(MONTH_COLS, start=1):
        ui.ws[f"{col}{row}"].value = m  # a number shown as "1월"
        ui.ws[f"{col}{row}"].number_format = t["month_fmt"]


def _by_month(ui: Ui) -> None:
    ui.section(7, t["by_month"], "B", "U")
    _month_heads(ui, 8, [("O", t["sum"]), ("P", t["yoy"]), ("Q:U", t["trend"])], t["year"])
    for i in range(3):
        r = 9 + i
        ui.cell(f"B{r}", f"=YEAR(TODAY())-{2 - i}", "0", bold=True, align="center", border=UNDER,
                color=ACCENT if i == 2 else TEXT)  # fmt: skip
        for col in MONTH_COLS:
            month = f'$B{r}&"-"&TEXT({col}$8,"00")'
            ui.cell(f"{col}{r}", f"=SUMIFS({INCOME},{tc(Tx.MONTH)},{month})", HEAT_ZERO, size=9,
                    align="right", border=UNDER)  # fmt: skip
        ui.cell(f"O{r}", f"=SUM(C{r}:N{r})", F_KRW, bold=True, align="right", border=UNDER)
        yoy = "" if i == 0 else f'=IF(O{r - 1}=0,"",O{r}/O{r - 1}-1)'
        ui.cell(f"P{r}", yoy, SIGNED_PCT, size=9, align="right", border=UNDER)
        ui.span(f"Q{r}:U{r}", value=ui.spark(f"C{r}:N{r}", "col"), border=UNDER)
        ui.ws.row_dimensions[r].height = 26
    updown(ui.ws, "P10:P11")
    ui.ws.conditional_formatting.add("C9:N11", style.heat())
    ui.ws.row_dimensions[12].height = 10


def _by_code(ui: Ui) -> None:
    first, last = layout.DIV_PAYERS.first_row, layout.DIV_PAYERS.last_row
    ui.section(first - 2, t["by_code"], "B", "U")
    after = [("O", t["ttm"]), ("P", t["all_short"]), ("Q", t["on_cost"]), ("R", t["on_value"]),
             ("S", t["count"]), ("T", t["last"]), ("U", t["share"])]  # fmt: skip
    _month_heads(ui, first - 1, after, t["code"])
    ui.cell(f"W{first - 1}", t["helper_row"], size=8, color=BG, align="center")
    ui.cell(f"X{first - 1}", t["helper_code"], size=8, color=BG, align="center")
    acc = layout.SPARK["acc"].ref()
    for k in range(1, last - first + 2):
        r = first + k - 1
        off = f"$W{r}=0"

        def pick(col: str, off: str = off, r: int = r) -> str:
            return f'IF({off},"",INDEX({hc(col)},$W{r}))'

        # Which holdings row is the k-th largest payer, and its code.
        ui.cell(f"W{r}", f"=IFERROR(MATCH({k},{hc(Hold.DIV_RANK)},0),0)", "0", size=8, color=BG)
        ui.cell(f"X{r}", "=" + pick(Hold.CODE), size=8, color=BG)
        ui.cell(f"B{r}", "=" + pick(Hold.NAME), bold=True, border=UNDER)
        for col in MONTH_COLS:
            paid = (
                f"SUMIFS({INCOME},{CODE},$X{r},{tc(Tx.MONTH_NUM)},{col}${first - 1},{DAY},{SINCE})"
            )
            ui.cell(f"{col}{r}", f'=IF({off},"",{paid})', HEAT_ZERO, size=9, align="right",
                    border=UNDER)  # fmt: skip
        cost, value = pick(Hold.COST_KRW), pick(Hold.VALUE_KRW)
        cells = [
            ("O", "=" + pick(Hold.DIV12), F_KRW, {"bold": True}),
            ("P", "=" + pick(Hold.DIV), F_KRW, {"color": MUTED}),
            ("Q", f'=IF({off},"",IF(N({cost})=0,"",O{r}/{cost}))', PCT2, {}),
            ("R", f'=IF({off},"",IF(N({value})=0,"",O{r}/{value}))', PCT2, {}),
            ("S", f'=IF({off},"",COUNTIFS({CODE},$X{r},{KIND},"{DIV}"))', "0", {}),
            ("T", f'=IF({off},"",MAXIFS({DAY},{CODE},$X{r},{KIND},"{DIV}"))', "yyyy-mm-dd",
             {"size": 9, "color": MUTED}),
        ]  # fmt: skip
        for col, formula, fmt, extra in cells:
            ui.cell(f"{col}{r}", formula, fmt, align="right", border=UNDER, **extra)  # type: ignore[arg-type]
        bar = f'IFERROR(SPARKLINE(N(O{r})/MAX($O${first}:$O${last}),{acc}),"")'
        ui.cell(f"U{r}", f'=IF({off},"",{bar})', border=UNDER)
        ui.ws.row_dimensions[r].height = 22
    ui.ws.conditional_formatting.add(f"C{first}:N{last}", style.heat())
    r = last + 1
    ui.cell(f"B{r}", t["interest"], color=MUTED, border=UNDER)
    for col in "CDEFGHIJKLMNQRSTU":
        ui.cell(f"{col}{r}", border=UNDER)
    ui.cell(f"O{r}", f'=SUMIFS({INCOME},{KIND},"{INT}",{DAY},{SINCE})', F_KRW, align="right",
            border=UNDER)  # fmt: skip
    ui.cell(f"P{r}", f'=SUMIFS({INCOME},{KIND},"{INT}")', F_KRW, color=MUTED, align="right",
            border=UNDER)  # fmt: skip
    foot = layout.DIV_LAST_ROW
    ui.span(f"B{foot}:U{foot}", size=8, color=MUTED, value=t["footer"].format(n=last - first + 1))
