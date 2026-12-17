"""The dashboard ("대시보드"): the state of things at a glance.

It copies no other sheet's table. It gathers each sheet's conclusion: the big
numbers, what to look at now (one sentence per sheet), the make-up, today, and
where the money came from. The detail stays on each sheet.
"""

from __future__ import annotations

from openpyxl.formatting.rule import Rule
from openpyxl.styles import Border, Font, Side
from openpyxl.utils import column_index_from_string
from openpyxl.utils import get_column_letter as col_of
from openpyxl.worksheet.worksheet import Worksheet

from ... import markets
from ...money import DECIMALS, rate_text, rate_way
from .. import cash, layout, short, style
from ..context import Build
from ..labels import DASHBOARD, DIVIDENDS, SHORT, Sheet, currencies, sheet_name
from ..layout import Cur, Hold, Month, Tx
from ..refs import Later, down, joined, sheet
from ..style import ACCENT, ALERT, AMOUNT, F_KRW, MUTED, UNDER, updown
from ..ui import Ui
from . import dashboard_charts, dashboard_logo
from .currencies import uncounted
from .inputs import dropdown, written
from .past_closes import at_cost_line

SIGNED = "+#,##0;-#,##0;0"
SIGNED_PCT = "+0.0%;-0.0%;0.0%"

#: Columns A to Z, in Excel's character widths: the margin, B to K, L, M to Y, the margin.
#: As the confirmed draft (#498): about 64 px, 32 px and 42 px.
WIDTHS = [2] + [8.43] * 10 + [3.86] + [5.29] * 13 + [2]
LAST_COL = 25  # Y, the last column in use
#: The header row's places, each the columns of its value and of its change, by how many
#: there are: four as the draft places them; five for a base with two indexes of its own.
STRIP = {
    4: (("F:G", "H:I"), ("J:K", "L:N"), ("O:Q", "R:T"), ("U:W", "X:Y")),
    5: (("E:F", "G:G"), ("H:I", "J:J"), ("K:M", "N:O"), ("P:R", "S:T"), ("U:W", "X:Y")),
}

#: A difference of two percentages, in points.
PP = '+0.0%"p";-0.0%"p";0.0%"p"'
#: The statistics table's rows, in `layout.STATS_PORTFOLIO`'s order: the words' key, how a
#: value and the difference show, and whether a higher value is the worse one.
STAT_ROWS = (
    ("cagr", SIGNED_PCT, PP, False),
    ("mdd", "0.0%", PP, False),
    ("dd", "0.0%", PP, False),
    ("vol", "0.0%", PP, True),
    ("sharpe", "0.00", "+0.00;-0.00;0.00", False),
    ("worst", "0.0%", PP, False),
    ("up", "0%", '+0%"p";-0%"p";0%"p"', False),
)

t = DASHBOARD
hc = layout.holdings
TOTAL = Later(layout.TOTAL_KRW.ref)
STOCK = Later(lambda: f"SUM({hc(Hold.VALUE_KRW)})")
CASH = Later(lambda: f"({TOTAL}-{STOCK})")
CASH_SHARE = Later(lambda: f"IF({TOTAL}=0,0,{CASH}/{TOTAL})")


def rank_row(k: int) -> str:
    """The holdings row of the k-th largest holding."""
    return layout.Cell(
        Sheet.LISTS, layout.RANK_ROW.first_col, layout.RANK_ROW.first_row + k - 1
    ).ref()


def top(k: int, col: str) -> str:
    return f"INDEX({hc(col)},{rank_row(k)})"


def has(k: int) -> str:
    return f"{rank_row(k)}>0"


def build(ctx: Build) -> None:
    ws = ctx[Sheet.DASHBOARD]
    ui = Ui(ws, wrap=None)
    style.paint(ws, layout.DASH_LAST_ROW, LAST_COL + 1)
    style.widths(ws, WIDTHS)
    ws.freeze_panes = "A3"  # the header row, rows 1 and 2, stays in view
    _top(ui, ctx.base)
    _band(ui, ctx.base)
    _trend(ui)
    _signals(ui, ctx.base)
    _benchmark(ui)
    _gain(ui, ctx.base)
    _income(ui, ctx.base)
    _largest(ui)
    _mix(ui)
    _today(ui)
    _realized_map(ui, ctx.base)
    _all_warnings(ui)
    dashboard_charts.build(ctx, ws)
    dashboard_logo.build(ws)


def _all_warnings(ui: Ui) -> None:
    """Every warning that applies, one a row, at the bottom (#300); empty rows when none.
    A row wraps onto a second line, as a long kind can run past the width."""
    rows = layout.WARNING_LIST
    ui.ws.row_dimensions[rows.first_row - 2].height = 10
    heading = f'=IF({layout.WARNING_FULL.ref()}="","","{t["all_warnings"]}")'
    above = f"B{rows.first_row - 1}:{rows.last_col}{rows.first_row - 1}"
    ui.span(above, value=heading, color=ALERT, bold=True)
    ui.ws.row_dimensions[rows.first_row - 1].height = 22
    for k in range(1, rows.rows + 1):
        r = rows.first_row + k - 1
        ui.span(
            f"B{r}:{rows.last_col}{r}", value=f"={_applying(k)}", size=9, color=ALERT, wrap=True
        )
        # The k-th row holds a kind from the k-th on. The 6th and 7th kinds add a sentence
        # per currency and run to five lines, so the rows they can reach are that tall (#342).
        ui.ws.row_dimensions[r].height = 68 if k <= 7 else 26


def warning_kinds() -> list[str]:
    """Each kind of warning, a formula with no "=", "" when it does not apply, in the line's
    order. The lists sheet holds each in a cell of its own (`layout.WARNING_KINDS`), so the
    line can show the first and count the rest (#300)."""
    # A typed price, 0 too, is a price: that code is not counted as having no quote (#536).
    no_px = f'COUNTIFS({hc(Hold.QTY)},">0",{hc(Hold.PRICE)},0,{hc(Hold.MANUAL)},"")'
    last = layout.CURRENCY_LAST_ROW
    cur = sheet(sheet_name(Sheet.CURRENCIES))
    sums, rates = (
        f"{cur}${c}${layout.CURRENCY_FIRST_ROW}:${c}${last}" for c in (Cur.SUM, Cur.RATE)
    )
    saved = f"SUM({hc(Hold.USING_SAVED)})"
    # Each currency valued at its latest exchange's rate, named with that exchange's date.
    codes, days = (f"{cur}${c}${layout.CURRENCY_FIRST_ROW}:${c}${last}"
                   for c in (Cur.CODE, Cur.TRADE_DAY))  # fmt: skip
    traded = (f'IFERROR(TEXTJOIN("",TRUE,FILTER("{t["trade_rate"]}"&{codes}&"{t["trade_rate_mid"]}"'
              f'&TEXT({days},"yyyy-mm-dd")&"{t["trade_rate_end"]}",{days}<>"")),"")')  # fmt: skip
    # The saved rate named with its day, or "day unknown", only while it is the rate used (#130).
    sdays, sunknown = (f"{cur}${c}${layout.CURRENCY_FIRST_ROW}:${c}${last}"
                       for c in (Cur.SAVED_USED_DAY, Cur.SAVED_USED_UNKNOWN))  # fmt: skip
    pre = f'"{t["saved_rate"]}"&{codes}&'
    saved_rate = (f'IFERROR(TEXTJOIN("",TRUE,FILTER({pre}"{t["saved_rate_mid"]}"'
                  f'&TEXT({sdays},"yyyy-mm-dd")&"{t["saved_rate_end"]}",ISNUMBER({sdays}))),"")'
                  f'&IFERROR(TEXTJOIN("",TRUE,FILTER({pre}"{t["saved_rate_unknown"]}",'
                  f'ISNUMBER({sunknown}))),"")')  # fmt: skip
    # The rows left out come first (#224, decided): the line shows the first kind only.
    # The rows counted as 0 for a missing amount follow them (#360, decided), then the
    # currencies past the rate slots, also left out of the total (#259).
    return [
        short.wrong_quantity_line(t["wrong_qty"], t["wrong_qty_end"]),
        short.missing_amount_line(t["no_amount"], t["no_amount_end"]),
        uncounted(cur, named=True),
        f'IF({no_px}>0,"{t["no_price"]}"&{no_px}&"{t["no_price_end"]}","")',
        f'IF(SUMPRODUCT(({sums}<>0)*({rates}=0))>0,"{t["no_rate"]}","")',
        traded,
        saved_rate,
        f'IF({saved}>0,"{t["saved"]}"&{saved}&"{t["saved_end"]}","")',
        short.line(SHORT["dash"], SHORT["dash_end"], SHORT["more"], SHORT["more_end"]),
        at_cost_line(),
        # Last: the longest one, whole on the line only with no count before it (#50).
        short.line(SHORT["unknown"], SHORT["unknown_end"], SHORT["more"], SHORT["more_end"],
                   unknown=True),
    ]  # fmt: skip


def _applying(k: int | None = None) -> str:
    """The kinds that apply, from the top; with `k`, the k-th of them or "". A kind that
    errs counts as one, so the error shows as it did on the joined line."""
    kinds = layout.WARNING_KINDS.ref()
    found = f'FILTER({kinds},IFERROR({kinds}<>"",TRUE))'
    return found if k is None else f'IF({k}>IFNA(ROWS({found}),0),"",INDEX({found},{k}))'


def _top(ui: Ui, base: str) -> None:
    ws = ui.ws
    # The header row (#48, #498), rows 1 and 2: the logo on the left, B to E (`dashboard_logo`,
    # #500), then places, each a name over a price and its change since the previous close;
    # the indexes first, then the rate of the largest foreign currency held, which a sheet
    # with none leaves blank. A line runs under it.
    for c in range(2, LAST_COL + 1):
        ui.cell(f"{col_of(c)}2", border=UNDER)
    indexes = markets.strip(base)
    *places, rate_place = STRIP[len(indexes) + 1]
    for place, (name, tick) in zip(places, indexes, strict=True):
        _strip_item(ui, place, name,
                    f'=IFERROR(GOOGLEFINANCE("{tick}","price"),"")',
                    f'=IFERROR(GOOGLEFINANCE("{tick}","changepct")/100,"")')  # fmt: skip
    _rate_item(ui, rate_place)
    # One row, no wrap: how many there are, when more than one, then the first warning
    # (#342). The count comes first so a long first warning cannot cut it off at Y.
    count = f'IF(n>1,"{t["more_warnings"]}"&n&"{t["more_warnings_end"]}","")'
    warning = f'=IFNA(LET(w,{_applying()},n,ROWS(w),{count}&TRIM(INDEX(w,1))),"")'
    w = layout.WARNING
    ui.span(f"{w.a1}:Y{w.row}", size=8, color=ALERT, bold=True, value=warning)
    for r, height in ((1, 22), (2, 32), (3, 18)):
        ws.row_dimensions[r].height = height


def _strip_item(ui: Ui, place: tuple[str, str], name: str, price: str, change: str) -> None:
    """One place of the header row: `name` over `price` and, right of it, `change`."""
    (first, value_end), (change_at, last) = (part.split(":") for part in place)
    ui.span(f"{first}1:{last}1", value=name, size=9, color=MUTED, bold=True)
    ui.span(f"{first}2:{value_end}2", value=price, fmt="#,##0.00", size=13, bold=True,
            align="left", border=UNDER)  # fmt: skip
    ui.span(f"{change_at}2:{last}2", value=change, fmt=SIGNED_PCT, size=11, align="left",
            border=UNDER)  # fmt: skip
    updown(ui.ws, f"{change_at}2")


def _rate_item(ui: Ui, place: tuple[str, str]) -> None:
    """The strip's last place: the largest foreign currency held against the base, its rate
    the way the rate line shows it (#47) and its change since the previous close, which is
    that of the shown number. The change comes from the pair's last two closes, as Google
    Finance gives no `changepct` for a currency; with none, or with no pair, it is blank."""
    fx, base = layout.TOP_FOREIGN.ref(), layout.BASE.ref()
    curs = down(Cur.CODE, layout.CURRENCY_FIRST_ROW, sheet(sheet_name(Sheet.CURRENCIES)),
                Cur.VS_BUY)  # fmt: skip
    now = f"IFERROR(VLOOKUP(fx_code,{curs},{layout.nth(Cur.CODE, Cur.RATE)},FALSE),0)"
    shown, before = (rate_way("fx_code", v, by="now_rate") for v in ("now_rate", "prev_rate"))
    head, none = f"LET(fx_code,{fx},now_rate,{now},", 'OR(fx_code="",now_rate<=0)'
    pair = f'GOOGLEFINANCE("CURRENCY:"&fx_code&{base},"price",TODAY()-7,TODAY())'
    name = f'IF({shown.n}>1,{shown.n}&" ","")&{shown.left}&"/"&{shown.right}'
    change = (f"IFERROR(LET(h,{pair},k,ROWS(h),prev_rate,now_rate/(INDEX(h,k,2)/INDEX(h,k-1,2)),"
              f'{shown.value}/{before.value}-1),"")')  # fmt: skip
    _strip_item(ui, place, f'={head}IF({none},"",{name}))',
                f'={head}IF({none},"",{shown.value}))',
                f'={head}IF({none},"",{change}))')  # fmt: skip


def _heading(ui: Ui, row: int, text: str, cols: str = "B:Y") -> None:
    """A block's heading band (#498) across `cols`, the name in its first columns: four of the
    wide ones from B, six of the narrow ones from M."""
    first, last = (column_index_from_string(c) for c in cols.split(":"))
    for c in range(first, last + 1):
        ui.cell(f"{col_of(c)}{row}", bg=style.BAND)
    name = f"{col_of(first)}{row}:{col_of(first + (3 if first == 2 else 5))}{row}"
    ui.span(name, value=text, bold=True, bg=style.BAND)


#: The band's text sizes, smaller than the draft's so that large amounts fit its columns.
TOTAL_SIZE = 36
FIGURE_SIZE = 14


def _band(ui: Ui, base: str) -> None:
    """The "내 자산" number band (#498), rows 4 to 8: a heading with the day, the base and the
    drop-down for the total in another currency, then the total on amber and five figures."""
    _heading(ui, 4, t["band"])
    day = f'=TEXT(TODAY(),"yyyy-mm-dd")&"  {t["base_is"]}"&{layout.BASE.ref()}'
    ui.span("F4:P4", value=day, size=9, bg=style.BAND)
    _view_in(ui, base)
    ui.span("B5:H5", value=_total_label(), size=9, color="000000", bold=True, bg=ACCENT)
    # The five amounts are the base's figures, or in the picked currency (#501); the sub lines
    # and the bar work from the base's, as a share is the same in either.
    ui.span("B6:H8", value="=" + _in_view(str(TOTAL), zero="-"), fmt=F_KRW, size=TOTAL_SIZE,
            color="000000", bold=True, bg=ACCENT, align="left")  # fmt: skip
    tracked = f'{layout.TRACK_CASH.ref()}="{layout.TRACKED}"'
    goal = str(GOAL)
    figures = (
        ("I", "J", t["today"], "=" + _in_view(str(TODAY), signed=True), SIGNED,
         f"=IF({STOCK}-{TODAY}=0,0,{TODAY}/({STOCK}-{TODAY}))", t["today_fmt"], True),
        ("K", "N", t["net_in"], "=" + _in_view(str(NET_IN), zero="-"), F_KRW,
         f'=IF({tracked},"{t["net_in_cash"]}","{t["net_in_stock"]}")', None, False),
        ("O", "R", t["made"], "=" + _in_view(str(MADE), signed=True), SIGNED,
         f'=IF({NET_IN}<=0,"",{MADE}/{NET_IN})', t["made_fmt"], True),
        ("S", "U", t["xirr"], f"={layout.XIRR.ref()}", SIGNED_PCT,
         layout.xirr_caption(t["xirr_short"], t["xirr_sub"]), None, True),
        ("V", "Y", t["goal"], "=" + _in_view(f'IF({goal}>0,{goal},"")', zero="-"), F_KRW,
         f'=IF({goal}>0,"{t["reached"]}"&TEXT({TOTAL}/{goal},"0%"),"{t["goal_unset"]}")', None,
         False),
    )  # fmt: skip
    side = Side(style="thin", color=style.LINE)
    for c1, c2, label, formula, fmt, sub, subfmt, colored in figures:
        ui.span(f"{c1}5:{c2}5", value=_view_label(label) if c1 in "IKOV" else label, size=9,
                bold=True, border=Border(left=side), wrap=True)  # fmt: skip
        ui.span(f"{c1}6:{c2}6", value=formula, fmt=fmt, size=FIGURE_SIZE, bold=True,
                align="left", border=Border(left=side))  # fmt: skip
        ui.span(f"{c1}8:{c2}8", value=sub, fmt=subfmt, size=9, color=MUTED, align="left",
                border=Border(left=side, bottom=side), wrap=True)  # fmt: skip
        if colored:
            if c1 in "IO":
                _signed_color(ui.ws, f"{c1}6")  # a number in the base, text once converted
            else:
                updown(ui.ws, f"{c1}6")
            if subfmt:
                updown(ui.ws, f"{c1}8")
    bar = ui.spark(f"MIN(MAX({TOTAL}/{goal},0),1)", "goal")[1:]  # empty row without a goal
    ui.span("V7:Y7", value=f'=IF({goal}>0,{bar},"")', border=Border(left=side))
    for r, height in ((4, 22), (5, 28), (6, 30), (7, 10), (8, 34), (9, 8)):
        ui.ws.row_dimensions[r].height = height


def _or_blank(ref: str) -> str:
    """Another cell's figure, "" while it has none (an empty cell would read as 0)."""
    return f'=IF({ref}="","",{ref})'


def _benchmark(ui: Ui) -> None:
    """The benchmark block (#498), rows 28 to 40: the portfolio's return, the chosen index's
    and their difference over one period, then the statistics of both (#496). Its left half,
    B to K, is the chart's place (#499)."""
    _heading(ui, 28, t["versus"])
    # The period starts at the first trade, or five years ago when that is later.
    start = layout.HISTORY_START.ref()
    since = (f'=IF(N({start})=0,"{t["since_none"]}","{t["since_pre"]}"&'
             f'TEXT({start},"yyyy-mm-dd")&"{t["since_post"]}")')  # fmt: skip
    ui.span("F28:U28", value=since, size=9, bg=style.BAND)
    # The choice of index (#48): a name from the list, or a ticker typed by hand, kept as
    # typed. The list is written into the rule so that it is still there after an import
    # into Google Sheets; an empty cell counts as the default.
    pick = layout.BENCH_CHOICE
    ui.span(f"{pick.a1}:Y{pick.row}", value=markets.DEFAULT_BENCHMARK, size=9, color="000000",
            bold=True, bg=style.PICK, align="center")  # fmt: skip
    dropdown(ui.ws, pick.a1, written(name for name, _, _ in markets.BENCHMARKS), strict=False)

    figures = (
        ("M", "P", t["mine"], layout.TWR, SIGNED_PCT, ACCENT),
        ("Q", "T", t["bench"], layout.BENCH_CHANGE_5Y, SIGNED_PCT, MUTED),
        ("U", "Y", t["diff"], layout.RETURN_DIFFERENCE, PP, None),
    )
    for c1, c2, label, source, fmt, mark in figures:
        border = Border(left=Side(style="thick", color=mark)) if mark else Border()
        ui.span(f"{c1}29:{c2}29", value=label, size=9, bold=True, border=border)
        ui.span(f"{c1}30:{c2}30", value=_or_blank(source.ref()), fmt=fmt, size=18, bold=True,
                align="left", border=border)  # fmt: skip
        updown(ui.ws, f"{c1}30")

    heads_ = (("M31:S31", t["metric"], "left"), ("T31:U31", t["mine"], "right"),
              ("V31:W31", t["bench"], "right"), ("X31:Y31", t["diff"], "right"))  # fmt: skip
    for rng, label, align in heads_:
        ui.span(rng, value=label, size=7, color=MUTED, bold=True, border=UNDER, align=align)
    for i, (key, fmt, diff_fmt, more_is_worse) in enumerate(STAT_ROWS):
        r = 32 + i
        mine, theirs, gap = (
            _or_blank(layout.Cell(a.on, a.first_col, a.first_row + i).ref())
            for a in (layout.STATS_PORTFOLIO, layout.STATS_BENCHMARK, layout.STATS_DIFFERENCE)
        )
        ui.span(f"M{r}:O{r}", value=t[f"st_{key}"], size=8, bold=True, border=UNDER)
        ui.span(f"P{r}:S{r}", value=t[f"st_{key}_sub"], size=8, color=MUTED, border=UNDER)
        ui.span(f"T{r}:U{r}", value=mine, fmt=fmt, bold=True, align="right", border=UNDER)
        ui.span(f"V{r}:W{r}", value=theirs, fmt=fmt, align="right", border=UNDER)
        ui.span(f"X{r}:Y{r}", value=gap, fmt=diff_fmt, bold=True, align="right", border=UNDER)
        # Green for the better side: a wider swing is the worse one.
        better, worse = (style.DOWN, style.UP) if more_is_worse else (style.UP, style.DOWN)
        for op, color in (("greaterThan", better), ("lessThan", worse)):
            rule = style.cell_is(op, "0", Font(color=color))
            ui.ws.conditional_formatting.add(f"X{r}", rule)

    rf = layout.RISK_FREE.ref()
    ui.span("M39:Y39", size=8, color=MUTED,
            value=f'=IF(ISNUMBER({rf}),"{t["rf_pre"]}"&TEXT({rf},"0.0%")&"{t["rf_post"]}",'
                  f'"{t["rf_none"]}")')  # fmt: skip
    # How the index's number is shown (its own currency, or the base), after the note on
    # dividends; why there is no number (#408) goes before it.
    note, change = layout.BENCH_NOTE.ref(), layout.BENCH_CHANGE.ref()
    only = t["price_only"]
    ui.span("M40:Y40", size=8, color=MUTED,
            value=f'=IF({note}="","{only}",IF({change}="",{note}&" · {only}",'
                  f'"{only} · "&{note}))')  # fmt: skip
    heights = {28: 22, 29: 20, 30: 28, 31: 20, **dict.fromkeys(range(32, 39), 22), 39: 18,
               40: 18, 42: 10}  # fmt: skip
    for r, height in heights.items():
        ui.ws.row_dimensions[r].height = height


#: The band's amounts as they are in the base, whatever the drop-down says (#501).
TODAY = Later(lambda: f"SUM({hc(Hold.TODAY_KRW)})")
MADE = Later(lambda: layout.MADE.ref())
NET_IN = Later(lambda: layout.NET_IN.ref())
GOAL = Later(lambda: f"N({layout.GOAL.ref()})")


def _picked() -> str:
    """The picked currency's rate into the base, `N(VIEW_RATE)`: 0 for the placeholder, the
    base and a rate that could not be had, the cases that stay in the base (#501)."""
    return f"N({layout.VIEW_RATE.ref()})"


def _in_view(raw: str, *, signed: bool = False, zero: str = "0") -> str:
    """The band's amount `raw` (formula text, in the base) in the picked currency (#501): the
    amount divided by that currency's rate (`VIEW_RATE`), held or not, with the decimals of
    that currency, `money.DECIMALS`. Left as it is, a number in the base's own format, for
    the placeholder, the base and a rate that could not be had. Text once converted, as a
    sheet's number format cannot follow the picked currency (a conditional format sets no
    number format in Google Sheets); a missing amount ("") stays missing."""
    whole = ",".join(f'c="{code}"' for code, places in DECIMALS.items() if places == 0)
    # FIXED, not TEXT: a number format written here would be a whole amount in the base's
    # build (`money.shown`).
    text = f"FIXED(x/r,IF(OR({whole}),0,2))"
    text = f'IF(x/r>0,"+","")&{text}' if signed else f'IF(x=0,"{zero}",{text})'
    return (f'LET(c,TRIM({layout.VIEW_CURRENCY.ref()}),r,{_picked()},x,{raw},'
            f'IF(OR(r<=0,x=""),x,{text}))')  # fmt: skip


def _view_label(word: str) -> str:
    """The band's label `word` with the picked currency in brackets once the amounts are in
    it: "오늘 변동 (USD)"; the word alone while they are in the base."""
    pick = f"TRIM({layout.VIEW_CURRENCY.ref()})"
    return f'=IF({_picked()}>0,"{word} ("&{pick}&")","{word}")'


def _total_label() -> str:
    """The total's label: "총자산 (USD)" once the total is in the picked currency (#501),
    "총자산 (KRW)" in the base. A currency picked that has no rate leaves the total in the
    base and says so after the label; the placeholder and the base say nothing more."""
    pick, base = f"TRIM({layout.VIEW_CURRENCY.ref()})", layout.BASE.ref()
    none = (
        f'IF(OR({pick}="",{pick}="{t["view_off"]}",{pick}={base}),"",'
        f'"{t["view_none_pre"]}"&{pick}&"{t["view_none_mid"]}"&{base}&"{t["view_none_end"]}")'
    )
    return f'=IF({_picked()}>0,"{t["total_name"]} ("&{pick}&")","{t["total"]}"&{none})'


def _signed_color(ws: Worksheet, a1: str) -> None:
    """`UP` for a gain and `DOWN` for a loss, on a cell that is a number in the base and text
    ("+1,234", "-1,234") once converted: the text's sign says which."""
    for sign, color, op in (("+", style.UP, ">"), ("-", style.DOWN, "<")):
        number = f"ISNUMBER({a1})"
        rule = f'IF({number},{a1}{op}0,LEFT({a1},1)="{sign}")'
        ws.conditional_formatting.add(a1, style.when(rule, Font(color=color)))


def _view_in(ui: Ui, base: str) -> None:
    """The drop-down on the band's right for the total in another currency. Its list is
    written into the rule, as a list taken from a range on another sheet is dropped when
    Google Sheets imports the file (#48)."""
    pick = layout.VIEW_CURRENCY
    ui.span(f"{pick.a1}:Y{pick.row}", value=t["view_off"], size=9, color="000000", bold=True,
            bg=style.PICK, align="center")  # fmt: skip
    dropdown(ui.ws, pick.a1, written((t["view_off"], *currencies(base)[1:])))


def _trend(ui: Ui) -> None:
    """The history's trend line."""
    # Rows 10 to 18 are the asset chart's place (#499); it stands over the trend line.
    for r, height in ((10, 20), (11, 28), (12, 20), *((r, 24) for r in range(14, 19))):
        ui.ws.row_dimensions[r].height = height
    days, total = layout.DAILY_COUNT.ref(), layout.history(layout.DAILY_COLS[1])
    ui.span("B10:Y10", value=f'=IF({days}<2,"{t["trend_wait"]}","{t["trend"]}")', size=9,
            color=MUTED, bold=True)  # fmt: skip
    chart = f'IFERROR(SPARKLINE({total},{layout.SPARK["line"].ref()}),"")'
    ui.span("B11:Y12", border=UNDER, value=f'=IF({days}<2,"",{chart})')
    ui.ws.row_dimensions[13].height = 10


def _top_share() -> str:
    """The largest holding's share of total assets."""
    return f"IF({TOTAL}=0,0,{top(1, Hold.VALUE_KRW)}/{TOTAL})"


def _off_band() -> str:
    """Buys and sells: every gap less those the verdict keeps, ABS(gap)<=tolerance, with
    the tolerance read as the verdict reads it (empty is 0, negative keeps none).
    Every code's gap, not only the rebalance table's 50 rows (#299)."""
    gaps, tol = layout.holdings(Hold.RB_GAP), f"N({layout.RB_TOLERANCE.ref()})"
    return f'(COUNT({gaps})-COUNTIFS({gaps},">="&-{tol},{gaps},"<="&{tol}))'


def short_signals() -> list[str]:
    """One short line of each watch signal, in `layout.SIGNAL_KEYS`' order, as formulas: the
    one fact the sentence is built round, about 20 characters, for the phone app (#493). A
    name is cut to 12 characters. Each reads what its sentence reads."""
    track, dd = layout.TRACK_CASH.ref(), layout.FROM_PEAK.ref()
    pct = '"0.0%"'
    fx_share = f"IF({TOTAL}=0,0,{layout.FOREIGN_ASSETS.ref()}/{TOTAL})"
    off_band, target_sum = _off_band(), layout.RB_TARGET_SUM.ref()
    return [
        f'=IF({has(1)},LEFT({top(1, Hold.NAME)},12)&" "&TEXT({_top_share()},{pct}),'
        f'"{t["short_focus_none"]}")',
        f'=IF({target_sum}=0,"{t["short_targets_unset"]}",IF({off_band}=0,'
        f'"{t["short_targets_ok"]}",{off_band}&"{t["short_targets_off"]}"))',
        f'=IF({track}<>"{layout.TRACKED}","{t["short_cash_untracked"]}",IF({cash.any_below()},'
        f'"{t["short_cash_negative"]}","{t["short_cash"]}"&TEXT({CASH_SHARE},{pct})))',
        f'="{t["short_fx"]}"&TEXT({fx_share},{pct})',
        f'="{t["short_div"]}"&TEXT({layout.DIV_YTD.ref()},"{AMOUNT}")&"{t["short_div_end"]}"',
        f'=IF({dd}="","{t["short_dd_wait"]}",IF({dd}>-{layout.AT_PEAK},"{t["short_dd_peak"]}",'
        f'"{t["short_dd_below"]}"&TEXT({dd},{pct})))',
    ]


def _signals(ui: Ui, base: str) -> None:
    """The watch list (#498), rows 20 to 26: each sheet's conclusion on one row, a status
    tag (warn, note or good), its name and one sentence.

    The status is a code, 1 warn, 2 note, 3 good; the cell's number format shows it as
    this language's word and the colours compare the number, so the words can change
    without touching a formula (#36). The rows follow `layout.SIGNAL_KEYS`, which the app
    names them by."""
    warn, note, good = 1, 2, 3
    shown = f'[=1]"{t["warn"]}";[=2]"{t["note"]}";"{t["good"]}"'
    track, dd, fx = layout.TRACK_CASH.ref(), layout.FROM_PEAK.ref(), layout.CHOSEN_FOREIGN.ref()
    top_share, off_band = _top_share(), _off_band()
    target_sum = layout.RB_TARGET_SUM.ref()
    curs = down(
        Cur.CODE, layout.CURRENCY_FIRST_ROW, sheet(sheet_name(Sheet.CURRENCIES)), Cur.VS_BUY
    )
    # The chosen foreign currency, the largest held unless one is picked (#48): its average
    # buy rate and today's rate (#38).
    avg = f"IFERROR(VLOOKUP({fx},{curs},{layout.nth(Cur.CODE, Cur.AVG_BUY)},FALSE),0)"
    now = f"IFERROR(VLOOKUP({fx},{curs},{layout.nth(Cur.CODE, Cur.RATE)},FALSE),0)"
    fx_share = f"IF({TOTAL}=0,0,{layout.FOREIGN_ASSETS.ref()}/{TOTAL})"
    # Cash is checked per currency, not summed (#47): one currency below zero is a warning
    # even when the others make the sum positive, and the line names each such currency.
    below, below_codes = cash.any_below(), cash.codes_below()
    # "1 USD당 평균 1,300.0 KRW에 샀고 지금은 1,450.0 KRW": the way that is 1 or more (#47).
    bought, today = (rate_way("fx_code", v, by="now_rate") for v in ("avg_rate", "now_rate"))
    fx_rate = joined(t["fx_rate"], n=bought.n, a=bought.left, b=bought.right,
                     avg=rate_text(bought.value), now=rate_text(today.value))  # fmt: skip
    signals = [
        (t["focus"], f'=IF({has(1)},IF({top_share}>0.2,{warn},{good}),"")',
         f'=IF({has(1)},"{t["focus_top"]}"&{top(1, Hold.NAME)}&"{t["focus_share"]}"&'
         f'TEXT({top_share},"0.0%")&"{t["is"]}"&IF({top_share}>0.2,"{t["focus_over"]}",""),'
         f'"{t["focus_none"]}")'),
        (t["targets"], f'=IF({target_sum}=0,{note},IF({off_band}=0,{good},{note}))',
         f'=IF({target_sum}=0,"{t["targets_unset"]}",IF({off_band}=0,"{t["targets_ok"]}",'
         f'{off_band}&"{t["targets_off"]}"&{layout.RB_FURTHEST.ref()}&" ("&'
         f'TEXT({layout.RB_FURTHEST_GAP.ref()},"+0.0%;-0.0%")&"{t["targets_end"]}"))'),
        (t["cash"], f'=IF({track}<>"{layout.TRACKED}",{note},IF({below},{warn},'
                    f'IF({CASH_SHARE}>0.3,{note},{good})))',
         f'=IF({track}<>"{layout.TRACKED}","{t["cash_untracked"]}",IF({below},'
         f'{below_codes}&"{t["cash_negative"]}",'
         f'"{t["cash_is"]}"&TEXT({CASH},"{AMOUNT}")&"{t["cash_share"]}"&TEXT({CASH_SHARE},"0.0%")'
         f'&"{t["is"]}"))'),
        (t["fx"], f'=IF({avg}=0,{note},IF({now}/{avg}-1<-0.05,{note},{good}))',
         f'="{t["fx_share"]}"&TEXT({fx_share},"0.0%")&"{t["is"]}"&LET(fx_code,{fx},'
         f'now_rate,{now},avg_rate,{avg},IF(avg_rate=0,"",{fx_rate}'
         f'&TEXT(now_rate/avg_rate-1,"+0.0%;-0.0%")&"{t["fx_end"]}"))'),
        (t["div"], f'={note}',
         f'="{t["div_year"]}"&TEXT({layout.DIV_YTD.ref()},"{AMOUNT}")&"{t["div_12"]}"&'
         f'TEXT({layout.DIV_TTM.ref()},"{AMOUNT}")&"{t["div_end"]}"'),
        (t["drawdown"], f'=IF({dd}="",{note},IF({dd}<-0.1,{warn},{good}))',
         f'=IF({dd}="","{t["dd_wait"]}",IF({dd}>-{layout.AT_PEAK},"{t["dd_peak"]}","{t["dd_below"]}"&'
         f'TEXT({dd},"0.0%")&"{t["dd_end"]}")&"{t["dd_link"]}")'),
    ]  # fmt: skip
    codes, name_col, text_col = (
        layout.SIGNAL_CODES, layout.SIGNAL_NAME_COL, layout.SIGNAL_TEXT_COL
    )  # fmt: skip
    choice = layout.CURRENCY_CHOICE
    _heading(ui, choice.row, t["watch"])
    # The rate line's currency (#48), at the heading's right: Auto, or a currency the build
    # lists. The list is written into the rule so that it survives an import into Google
    # Sheets; one that is not held (never bought, or sold out) behaves as Auto, and the
    # currency sheet's card follows.
    ui.span(f"M{choice.row}:R{choice.row}", value=t["fx_choice"], size=9, bold=True,
            bg=style.BAND, align="right")  # fmt: skip
    ui.span(f"{choice.a1}:Y{choice.row}", value=t["fx_auto"], size=9, color="000000", bold=True,
            bg=style.PICK, align="center")  # fmt: skip
    dropdown(ui.ws, choice.a1, written((t["fx_auto"], *currencies(base)[1:])))
    ui.ws.row_dimensions[choice.row].height = 22
    for i, (label, status, text) in enumerate(signals):
        r = codes.first_row + i
        ui.td(f"{codes.first_col}{r}", status, shown, size=8, align="center")
        ui.span(f"{name_col}{r}:D{r}", value=label, bold=True, border=UNDER)
        ui.span(f"{text_col}{r}:Y{r}", value=text, size=9, border=UNDER)
        ui.ws.row_dimensions[r].height = 22
    # The draft's tags: warn a filled white tag, note bold, good muted. A tag holds no
    # colour of its own: green and red are kept for values.
    looks = (
        (warn, Font(color="000000", bold=True), style.fill(style.TEXT)),
        (note, Font(color=style.TEXT, bold=True), None),
        (good, Font(color=MUTED), None),
    )
    for code, font, fill in looks:
        rule = style.cell_is("equal", str(code), font, fill)
        ui.ws.conditional_formatting.add(codes.a1, rule)
    ui.ws.row_dimensions[codes.last_row + 1].height = 10


def gain_parts() -> list[tuple[str, str]]:
    """Where the gain came from, each part's name and formula, in the order the app reads it
    (`layout.PARTS`, on the lists sheet)."""
    tc = layout.trades
    return [
        (t["unrealized"], f"={STOCK}-SUM({hc(Hold.COST_KRW)})"),
        (t["realized"], f"=SUM({tc(Tx.REALIZED_KRW)})"),
        (t["income"], f"=SUM({tc(Tx.INCOME_KRW)})"),
        (t["fx_gain"], f"=SUM({tc(Tx.FX_GAIN)})+{layout.FX_GAIN_OPEN.ref()}"),
    ]


def _gain(ui: Ui, base: str) -> None:
    """ "번 돈의 구성" (#498), rows 43 to 50, B to K: what was made, then its four parts, the
    largest first, each a bar from one zero line (a loss runs left), an amount and a share of
    what was made, then their total. A share is empty when what was made is 0 or less."""
    _heading(ui, 43, t["parts"], "B:K")
    ui.span("B44:E44", value=f"{t['made']} ({base})", size=9, color=MUTED)
    ui.span("F44:K44", value=t["share_of_made"], size=9, color=MUTED, align="right")
    ui.span("B45:F45", value=f"={layout.MADE.ref()}", fmt=SIGNED, size=22, bold=True, align="left")
    updown(ui.ws, "B45")
    bars, parts = layout.GAIN_BARS, layout.PARTS
    first, last = bars.first_row, bars.last_row
    total = last + 1
    biggest = f"MAX(MAX($H${first}:$H${last}),-MIN($H${first}:$H${last}),1)"
    down_rtl, up = layout.SPARK["down_rtl"].ref(), layout.SPARK["up"].ref()
    money, share = '+#,##0;-#,##0;"-"', "0.0%"
    made = f"N({layout.MADE.ref()})"
    zero = Border(left=Side(style="thin", color=style.TEXT), bottom=UNDER.bottom)
    for k, r in enumerate(range(first, total), 1):
        # Sorted by the amount itself, so a loss comes last.
        ranked = f"SORT({parts.ref()},{parts.cols},FALSE)"
        # Wrapped: `Dividends and interest` takes two lines of the two columns.
        ui.span(f"B{r}:C{r}", value=f"=INDEX({ranked},{k},1)", border=UNDER, wrap=True)
        # Two columns a side, so a loss and a gain of one size are one length.
        loss = f"SPARKLINE(-H{r}/{biggest},{down_rtl})"
        won = f"SPARKLINE(H{r}/{biggest},{up})"
        ui.span(f"D{r}:E{r}", border=UNDER, value=f'=IFERROR(IF(H{r}<0,{loss},""),"")')
        ui.span(f"F{r}:G{r}", border=UNDER, value=f'=IFERROR(IF(H{r}>0,{won},""),"")')
        ui.ws[f"F{r}"].border = zero
        ui.span(f"H{r}:I{r}", value=f"=INDEX({ranked},{k},{parts.cols})", fmt=money, bold=True,
                align="right", border=UNDER)  # fmt: skip
        ui.span(f"J{r}:K{r}", value=f'=IF({made}<=0,"",H{r}/{made})', fmt=share, align="right",
                border=UNDER)  # fmt: skip
    ui.span(f"B{total}:G{total}", value=t["sum"], bold=True, border=UNDER)
    ui.span(f"H{total}:I{total}", value=f"=SUM(H{first}:H{last})", fmt=money, bold=True,
            align="right", border=UNDER)  # fmt: skip
    ui.span(f"J{total}:K{total}", value=f'=IF({made}<=0,"",SUM(J{first}:J{last}))', fmt=share,
            bold=True, align="right", border=UNDER)  # fmt: skip
    updown(ui.ws, f"H{first}:H{total}")
    heights = {43: 22, 44: 16, 45: 34, **dict.fromkeys(range(first, total), 30), total: 20, 51: 10}
    for r, height in heights.items():
        ui.ws.row_dimensions[r].height = height


def _income(ui: Ui, base: str) -> None:
    """Dividends and interest (#498), rows 43 to 50, M to Y: the last twelve months' total as
    the dividends sheet has it (a year back from today), its twelfth, and a column for each of
    the last twelve calendar months, this one, not over yet, in amber."""
    _heading(ui, 43, t["flow"], "M:Y")
    ttm = layout.DIV_TTM.ref()
    ui.span("M44:S44", value=f"{t['twelve']} ({base})", size=9, color=MUTED)
    ui.span("T44:Y44", value=t["monthly"], size=9, color=MUTED, align="right")
    ui.span("M45:S45", value=f"={ttm}", fmt=F_KRW, size=22, bold=True, align="left")
    ui.span("T45:Y45", value=f"={ttm}/12", fmt=F_KRW, size=22, bold=True, align="right")
    months, lists = layout.MONTHS, sheet(sheet_name(Sheet.LISTS))
    column = f"{lists}${Month.INCOME}${months.first_row}:${Month.INCOME}${months.last_row}"
    # A chart to a month, in its name's own column: one chart over all twelve would give them
    # equal widths, which the columns do not have. They share one top, so heights compare.
    narrow = min(WIDTHS[13:25])  # N to Y
    for i in range(months.rows):
        col, row = col_of(14 + i), months.first_row + i
        now = i == months.rows - 1
        value = f"{lists}${Month.INCOME}${row}"
        options = (f'{{"charttype","column";"ymin",0;"ymax",MAX({column});'
                   f'"color","#{ACCENT if now else MUTED}"}}')  # fmt: skip
        # The value between zeros, which leave the gaps: a chart shares its cell's width
        # among its values, so a wider column takes more zeros and its bar is as thick as
        # the others, a third of the narrowest column. A month with nothing draws nothing.
        side = ",".join("0" * round((WIDTHS[13 + i] * 3 / narrow - 1) / 2))
        bar = f"SPARKLINE({{{side},{value},{side}}},{options})"
        ui.span(f"{col}46:{col}49", value=f'=IFERROR(IF(N({value})>0,{bar},""),"")', border=UNDER)
        month = f"{lists}${Month.MONTH}${row}"
        ui.cell(f"{col}50", f'=IFERROR(VALUE(RIGHT({month},2)),"")', DIVIDENDS["month_fmt"],
                size=8, color=ACCENT if now else MUTED, bold=now, align="center")  # fmt: skip


SHARE = '0.0%;-0.0%;"-"'
#: The monthly map's text size: its columns are 5.29 characters wide.
HEAT_SIZE = 7


def _largest(ui: Ui) -> None:
    """The biggest holdings (#498), rows 52 to 59, B to K: the largest one's share and the
    largest three's, then five names, each a bar against the largest and its share."""
    _heading(ui, 52, t["largest"], "B:K")
    ui.span("F52:K52", value=t["of_total"], size=9, bg=style.BAND, align="right")
    ui.span("B53:E53", value=t["top_one"], size=9, color=MUTED)
    ui.span("H53:K53", value=t["top_three"], size=9, color=MUTED, align="right")
    ui.span("B54:E54", value="=I55", fmt=SHARE, size=22, bold=True, align="left")
    ui.span("H54:K54", value=f'=IF({has(1)},SUM(I55:I57),"")', fmt=SHARE, size=22, bold=True,
            align="right")  # fmt: skip
    for k in range(1, 6):
        r = 54 + k
        first = k <= 3
        ui.span(f"B{r}:C{r}", value=f'=IF({has(k)},{top(k, Hold.NAME)},"")', bold=first,
                border=UNDER)  # fmt: skip
        options = f'{{"charttype","bar";"max",1;"color1","#{style.TEXT if first else MUTED}"}}'
        bar = f"SPARKLINE(MAX(N(I{r})/N($I$55),0),{options})"
        ui.span(f"D{r}:H{r}", value=f'=IFERROR(IF(N($I$55)>0,{bar},""),"")', border=UNDER)
        share = f'=IF({has(k)},IF({TOTAL}=0,0,{top(k, Hold.VALUE_KRW)}/{TOTAL}),"")'
        ui.span(f"I{r}:K{r}", value=share, fmt=SHARE, bold=first, align="right", border=UNDER)


def _mix(ui: Ui) -> None:
    """Asset classes and currencies (#498), rows 52 to 59, M to Y: the largest of each and its
    share, then names and shares, largest first, the fifth row the rest together when there
    are more. The columns left of the lists are the doughnuts' places (#499)."""
    _heading(ui, 52, t["mix"], "M:Y")
    lists, cur = (sheet(sheet_name(s)) for s in (Sheet.LISTS, Sheet.CURRENCIES))
    area = layout.CLASS_SHARES
    first = area.first_row
    codes, shares = (f"{cur}${c}${layout.CURRENCY_FIRST_ROW}:${c}${layout.CURRENCY_LAST_ROW}"
                     for c in (Cur.CODE, Cur.SHARE))  # fmt: skip
    # A currency spent to the last unit can leave a sum's last digits: under a millionth.
    held = (f'SORT(FILTER(HSTACK({codes},{shares}),{codes}<>"",ISNUMBER({shares}),'
            f"ROUND({shares},6)<>0),2,FALSE)")  # fmt: skip
    heads_ = (("M53:S53", t["top_class"], f"{lists}${area.first_col}${first}"),
              ("T53:Y53", t["top_currency"], f"INDEX({held},1,1)"))  # fmt: skip
    for rng, label, name in heads_:
        ui.span(rng, value=f'="{label}"&IFERROR({name},"")', size=9, color=MUTED)
    ui.span("M54:S54", value="=R55", fmt=SHARE, size=22, bold=True, align="left")
    ui.span("T54:Y54", value="=X55", fmt=SHARE, size=22, bold=True, align="left")
    for i in range(5):
        r = 55 + i
        own, share = (f"{lists}${c}${first + i}" for c in (area.first_col, area.last_col))
        name, amount = (f'IFERROR(INDEX({held},{i + 1},{n}),"")' for n in (1, 2))
        if i == 4:
            more = f'{lists}${area.first_col}${first + 5}<>""'
            # What the four leave, not a sum of rows: the lists block stops at eight classes.
            four = f"SUM({lists}${area.last_col}${first}:${area.last_col}${first + 3})"
            rest = f"IF({TOTAL}=0,0,1-{four})"
            own, share = f'IF({more},"{t["others"]}",{own})', f"IF({more},{rest},{share})"
            many = f"IFERROR(ROWS({held}),0)>5"
            top4 = f"SUM(ARRAY_CONSTRAIN(INDEX({held},0,2),4,1))"
            name = f'IF({many},"{t["others"]}",{name})'
            amount = f"IF({many},SUM({shares})-{top4},{amount})"
        # The share takes two columns, as `100.0%` does not fit one.
        ui.span(f"O{r}:Q{r}", value=f'={own}&""', size=8, border=UNDER)
        ui.span(f"R{r}:S{r}", value=f'=IF(O{r}="","",{share})', fmt=SHARE, size=9, bold=True,
                align="right", border=UNDER)  # fmt: skip
        ui.cell(f"W{r}", f"={name}", size=9, border=UNDER)
        ui.span(f"X{r}:Y{r}", value=f'=IF(W{r}="","",{amount})', fmt=SHARE, size=9, bold=True,
                align="right", border=UNDER)  # fmt: skip
    heights = {52: 22, 53: 16, 54: 34, **dict.fromkeys(range(55, 60), 20), 60: 10}
    for r, height in heights.items():
        ui.ws.row_dimensions[r].height = height


def _realized_map(ui: Ui, base: str) -> None:
    """Realised gain by year and month (#498), rows 61 to 65, M to Y, from the lists sheet's
    block (#497): a filled cell a month with a gain or a loss, brighter from half the largest
    month up. A base without decimals shows units of 10,000, one with decimals the amount and
    `1.2K` from 1,000; either way an amount under one shown unit has one decimal, so it is
    never a bare 0. A month of 0 is left as an empty one."""
    whole = DECIMALS[base] == 0
    _heading(ui, 61, t["realized_map"], "M:Y")
    unit = t["unit_man" if whole else "unit_k"].format(base=base)
    ui.span("S61:Y61", value=unit, size=9, bg=style.BAND, align="right")
    area, lists = layout.REALIZED_BY_MONTH, sheet(sheet_name(Sheet.LISTS))
    left = column_index_from_string(area.first_col)
    # No thousands separator and, from 10K, no decimal: five characters are what fits.
    signed = '"+0;-0;0"'
    for j in range(area.cols):
        ui.cell(f"{col_of(14 + j)}62", j + 1, DIVIDENDS["month_fmt"], size=8, color=MUTED,
                align="center")  # fmt: skip
    for y in range(area.rows):
        r, source = 63 + y, area.first_row + y
        ui.cell(f"M{r}", f"={lists}${layout.REALIZED_YEAR_COL}${source}", "0", size=8,
                color=MUTED, bold=True)  # fmt: skip
        for j in range(area.cols):
            v = f"{lists}${col_of(left + j)}${source}"
            shown_unit = 10000 if whole else 1
            part = f'TEXT({v}/{shown_unit},"+0.0;-0.0")'
            if whole:
                more = f"TEXT(ROUND({v}/10000),{signed})"
            else:
                thousands = (f'IF(ABS({v})>=9950,TEXT({v}/1000,{signed}),'
                             f'TEXT({v}/1000,"+0.0;-0.0"))&"K"')  # fmt: skip
                more = f"IF(ABS({v})>=999.5,{thousands},TEXT(ROUND({v}),{signed}))"
            text = f"IF(ABS({v})<{shown_unit},{part},{more})"
            # Rounded to the cent: a sum's last digits are no gain.
            ui.cell(f"{col_of(14 + j)}{r}", f'=IF(ROUND(N({v}),2)=0,"",{text})', size=HEAT_SIZE,
                    bold=True, bg=style.PANEL, align="center")  # fmt: skip
    # The cell shows text, so the colours read its amount where it comes from.
    offset = f"ADDRESS(ROW()-{63 - area.first_row},COLUMN()+{left - 14})"
    value = f'ROUND(N(INDIRECT("{lists}"&{offset})),2)'
    every = f'INDIRECT("{lists}{area.a1}")'
    half = f"MAX(MAX({every}),-MIN({every}))/2"
    for cond, color in ((f"{value}>0,{value}>={half}", style.TILE_UP_BIG),
                        (f"{value}>0", style.TILE_UP),
                        (f"{value}<0,{value}<=-{half}", style.TILE_DOWN_BIG),
                        (f"{value}<0", style.TILE_DOWN)):  # fmt: skip
        rule = style.when(f"AND({cond})", fill=style.fill(color))
        rule.stopIfTrue = True
        ui.ws.conditional_formatting.add(f"N63:Y{62 + area.rows}", rule)


def _today(ui: Ui) -> None:
    """Today's map (#498), rows 61 to 65, B to K: the ten largest holdings, each a name over
    today's change, on a colour that is brighter from 2% up."""
    _heading(ui, 61, t["map"], "B:K")
    ui.span("F61:K61", value=t["map_note"], size=9, bg=style.BAND, align="right")
    tiles = ((">=0.02", style.TILE_UP_BIG), (">0", style.TILE_UP),
             ("<=-0.02", style.TILE_DOWN_BIG), ("<0", style.TILE_DOWN))  # fmt: skip
    for k in range(1, 11):
        c = 2 + 2 * ((k - 1) % 5)
        r0 = 62 + 2 * ((k - 1) // 5)
        a, b = col_of(c), col_of(c + 1)
        pct = f"${a}${r0 + 1}"
        ui.span(f"{a}{r0}:{b}{r0}", value=f'=IF({has(k)},{top(k, Hold.NAME)},"")', size=10,
                bold=True, bg=style.TILE, align="center")  # fmt: skip
        change = f'=IF({has(k)},{top(k, Hold.CHANGE)},"")'
        ui.span(f"{a}{r0 + 1}:{b}{r0 + 1}", value=change, fmt='+0.00%;-0.00%;"-"', size=14,
                bold=True, bg=style.TILE, align="center")  # fmt: skip
        for cond, color in tiles:
            rule: Rule = style.when(f"N({pct}){cond}", fill=style.fill(color))
            rule.stopIfTrue = True
            ui.ws.conditional_formatting.add(f"{a}{r0}:{b}{r0 + 1}", rule)
    for r, height in ((62, 22), (63, 28), (64, 28), (65, 28), (66, 10)):
        ui.ws.row_dimensions[r].height = height
