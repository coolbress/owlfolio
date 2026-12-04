"""The input sheet ("입력"): the only sheet a person writes in.

① trades (A:L, B and D hidden) with an automatic check beside each row (M:Q);
② the ticker settings table (S:W, its check in X), one row per code a person sets
something for, and beside it the codes found in the trades (Z:AA), read-only;
③ settings (AC:AD). Picking a row's type lights up the cells it needs and dims the
ones it does not use. The automatic columns (M:Q, X, Z:AA) fill from their heading
cell, so a sort of the data rows leaves their formulas in place.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Literal

from openpyxl.styles import Alignment, Border, Font
from openpyxl.utils import column_index_from_string
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.worksheet import Worksheet

from ... import sample
from ...trades import Kind
from .. import layout, style
from ..context import Build
from ..labels import (
    INPUT,
    INPUT_FOUND_HEADS,
    INPUT_SETTINGS_HEADS,
    INPUT_TICKER_HEADS,
    INPUT_TRADE_HEADS,
    AssetClass,
    Sheet,
    class_name,
    currencies,
    english,
    kind_name,
    sheet_name,
)  # fmt: skip
from ..layout import Check, Found, Hold, In, Set, Tx
from ..refs import any_of, arr, down, normal_code, sheet, text
from ..style import ALERT, F_KRW, F_LOCAL, F_PRICE, F_QTY, INPUT_FG, put

FIRST, LAST = layout.TRADE_FIRST_ROW, layout.TRADE_LAST_ROW
SLOT_LAST = layout.HOLDING_LAST_ROW
TICKER_LAST = layout.TICKER_LAST_ROW
#: The trade headings that wrap are wider by the filter button, which takes about three
#: characters of the cell (seen in Google Sheets, #47): F, G, H, J and K. J's one word,
#: 수수료·세금, broke at 13 beside the button.
WIDTHS = (13, 8, 10, 12, 15, 19, 11, 13, 17, 16, 14, 18, 18, 12, 13, 12, 36, 2, 16, 18, 11, 10,
          13, 18, 2, 16, 26, 2, 26, 14)  # fmt: skip
#: Wider columns in English, so that a heading's words and a drop-down's choice
#: (`Sell currency`, `Domestic stocks`) with its arrow show whole (#36, #47), each trade
#: heading with the filter button beside it (#47: C, G, H and K); the heading row is
#: taller for its four lines.
WIDTHS_EN = {In.ACCOUNT: 13, In.KIND: 20, In.CUR: 14, In.QTY: 16, In.AMOUNT: 23,
             In.TO_ACCOUNT: 16, Check.UNIT: 13, Set.CLASS: 21, Set.TARGET: 13}  # fmt: skip
HEAD_HEIGHT_EN = 60
#: Input formats; the code is text so 005930 keeps its zeros, and so is an account name.
FORMATS = {In.DAY: "yyyy-mm-dd", In.CODE: "@", In.QTY: F_QTY, In.AMOUNT: F_PRICE,
           In.FEE: F_LOCAL, In.TO_ACCOUNT: "@"}  # fmt: skip
CHECK_FORMATS = ((Check.NAME, None), (Check.UNIT, F_PRICE), (Check.NET_KRW, F_KRW),
                 (Check.REALIZED_KRW, '+#,##0;-#,##0;"-"'), (Check.MESSAGE, None))  # fmt: skip


#: The spacer column between the check and the ticker table. Its last-trade-row cell holds
#: one value drawn in the ground's own colour, so an import keeps every styled row above it.
ANCHOR = "R"


def k(kind: Kind) -> str:
    """The code a typed type word is compared as."""
    return kind.value


#: The trade columns a person writes, in order (`layout.TRADE_COLS`).
TRADE_INPUTS = (In.DAY, In.ACCOUNT, In.KIND, In.CODE, In.CUR, In.QTY, In.AMOUNT, In.FEE,
                In.TO_ACCOUNT, In.MEMO)  # fmt: skip
#: The ticker settings table's columns a person writes, in the order of a sample `Setting`.
SETTING_INPUTS = (Set.CODE, Set.NAME, Set.CLASS, Set.TARGET, Set.MANUAL)
SETTING_FORMATS = {Set.CODE: "@", Set.TARGET: "0.0%", Set.MANUAL: F_PRICE}


def rows(col: str, last_col: str | None = None) -> str:
    """The styled trade rows of `col` (to `last_col`), as a plain range."""
    return f"{col}{FIRST}:{last_col or col}{LAST}"


def box(col: str) -> str:
    """This sheet's column from the first trade row to its end, so added rows are read too."""
    return down(col, FIRST)


def rows_on(on: Sheet, col: str, first: int, last: int) -> str:
    return f"{sheet(sheet_name(on))}${col}${first}:${col}${last}"


def written(words: Iterable[str]) -> str:
    """A drop-down's list written into the rule: Google Sheets drops, on import, a list
    rule whose source is another sheet's range."""
    return '"' + ",".join(words) + '"'


def dropdown(
    ws: Worksheet, rng: str, source: str, *, strict: bool = True, warn: str | None = None
) -> None:
    """A drop-down list: refusing other values (`strict`), warning with `warn` and keeping
    them, or saying nothing."""
    dv = DataValidation(type="list", formula1=source, allow_blank=True)
    dv.showErrorMessage = strict or warn is not None
    if warn is not None:
        dv.errorStyle, dv.error = "warning", warn
    dv.add(rng)
    ws.add_data_validation(dv)


def checked(
    ws: Worksheet, rng: str, kind: Literal["date", "decimal"], low: str, message: str
) -> None:
    dv = DataValidation(type=kind, operator="greaterThanOrEqual", formula1=low, allow_blank=True)
    dv.error, dv.errorTitle, dv.showErrorMessage = message, INPUT["retry"], True
    dv.add(rng)
    ws.add_data_validation(dv)


def headed(ws: Worksheet, col: str, formula: str) -> None:
    """Put `col`'s array `formula` in its heading cell, under the heading's own text.

    The column fills from the heading row down, so sorting the data rows, even
    with this column selected, cannot carry the formula away (#34).
    """
    cell = ws[f"{col}{FIRST - 1}"]
    label = '"' + text(str(cell.value)).replace("\n", '"&CHAR(10)&"') + '"'
    cell.value = f"=VSTACK({label},{formula.removeprefix('=')})"


def _check_message() -> str:
    """The first problem with a trade row, as words in its check column."""
    t = INPUT
    day, kind, code, qty, amount = (box(c) for c in (In.DAY, In.KIND, In.CODE, In.QTY, In.AMOUNT))
    kc = "kc"  # the row's type as its code, named by the LET below
    need_code = any_of(kc, k(Kind.BUY), k(Kind.SELL), k(Kind.DIVIDEND), k(Kind.SPLIT))
    need_qty = any_of(kc, *(k(x) for x in (Kind.BUY, Kind.SELL, Kind.FX_BUY, Kind.FX_SELL,
                                           Kind.SPLIT)))  # fmt: skip
    cash = any_of(kc, *(k(x) for x in (Kind.DEPOSIT, Kind.WITHDRAWAL, Kind.DIVIDEND,
                                       Kind.INTEREST)))  # fmt: skip
    fx = any_of(kc, k(Kind.FX_BUY), k(Kind.FX_SELL))
    # The calculation sheet may be shorter than this one once rows are added here, and
    # arrays of different heights do not combine: its value is looked up by row instead.
    held_col = layout.column(Sheet.TRADES, Tx.HELD, FIRST)
    held = f'XLOOKUP(ROW({kind}),ROW({held_col}),{held_col},"")'
    today_col = layout.column(Sheet.TRADES, Tx.AT_TODAY, FIRST)
    # An error there (an amount typed as text) leaves the note out, not shows the error.
    at_today = f"IFERROR(XLOOKUP(ROW({kind}),ROW({today_col}),{today_col},0),0)"
    # A withdrawal or a sale of a currency beyond what is held (#47), named with its amount.
    over_col, cur_col = (layout.column(Sheet.TRADES, x, FIRST) for x in (Tx.FX_EXCESS, Tx.CUR))
    # Rounded to cents before it is shown or tested whole: a remainder of 1e-8 showed
    # 700,000.00 KRW (#109).
    over, short = (
        f"ROUND(IFERROR(XLOOKUP(ROW({kind}),ROW({col}),{col},0),0),2)"
        for col in (over_col, layout.column(Sheet.TRADES, Tx.FX_SHORT, FIRST))
    )
    over_cur = f'XLOOKUP(ROW({kind}),ROW({cur_col}),{cur_col},"")'
    over_kind = any_of(kc, k(Kind.WITHDRAWAL), k(Kind.FX_SELL))

    def amount_of(x: str) -> str:
        """In the currency held, not the base: cents only when it has them (always above 0)."""
        return f'TEXT({x},IF({x}=INT({x}),"#,###","#,##0.00"))&" "&{over_cur}'

    over_text = (f'"{t["over_start"]}"&{amount_of(over)}&IF({kc}="{k(Kind.WITHDRAWAL)}",'
                 f'"{t["over_withdrawn"]}","{t["over_sold"]}")')  # fmt: skip
    # A buy's shortfall converted from the base at today's rate (#47): a note, in grey.
    converted = f'{amount_of(short)}&"{t["converted_end"]}"'
    typed = f"TRIM({code})"
    # A row left out of the totals because its currency is unknown (#38).
    # The trade calculation's own test (`trades._pulled`): the same code key and range.
    curs = layout.column(Sheet.HOLDINGS, Hold.CODE, layout.HOLDING_FIRST_ROW, Hold.CUR)
    cd = normal_code(code)
    known = f'IFERROR(VLOOKUP({cd},{curs},{layout.nth(Hold.CODE, Hold.CUR)},FALSE),"")'
    unknown = f'(1-{fx})*({cd}<>"")*({known}="")'
    # An exchange's code is the currency bought or sold, and its money is the base (#47).
    base, money = layout.BASE.ref(), f"TRIM({box(In.CUR)})"
    not_currency = f'(1-REGEXMATCH({cd}&"","^[A-Z]{{3}}$"))'
    between = f'({money}<>"")*({money}<>{base})'
    return (
        f"=ARRAYFORMULA(LET({kc},{layout.kind_code(kind)},"
        f'IF({kind}="",,IF({kc}="","{t["unknown_kind"]}",IF({day}="","{t["need_date"]}",'
        f'IF((1-{fx})*REGEXMATCH({typed}&"","^[0-9]{{6}}$")>0,'
        f'"KRX:"&{typed}&"{t["bare_code_end"]}",'
        f'IF({need_code}*({code}="")>0,"{t["need_code"]}",'
        f'IF({unknown}>0,"{t["need_currency"]}",'
        f'IF({fx}*{not_currency}>0,"{t["fx_currency"]}",'
        f'IF({fx}*({cd}={base})>0,{base}&"{t["fx_base"]}",'
        f'IF({fx}*{between}>0,"{t["fx_between"]}",'
        f'IF({need_qty}*({qty}="")+{fx}*({qty}<=0)>0,"{t["need_qty"]}",'
        f'IF({cash}*({qty}<>"")>0,"{t["no_qty"]}",'
        f'IF(({kc}<>"{k(Kind.SPLIT)}")*({amount}="")>0,"{t["need_amount"]}",'
        f'IF(ISNUMBER({held})*({held}<0)>0,"{t["short"]}",'
        f"IF({over_kind}*({over}>0)>0,{over_text},"
        # Not a problem, a note, in grey (`_trade_cells`): any red message comes first.
        f"IF({short}>0,{converted},"
        f'IF({at_today}=1,"{t["at_today"]}",""))))))))))))))))))'
    )


def _trades(ws: Worksheet, ctx: Build) -> None:
    style.note(ws, "A3", INPUT["trades"], INPUT_FG)
    style.note(ws, f"{Check.NAME}3", INPUT["check"])
    style.header(ws, 4, 1, INPUT_TRADE_HEADS, height=56)
    _trade_cells(ws)
    anchor = put(ws, f"{ANCHOR}{LAST}", ".", color=style.BG, border=Border())
    anchor.fill = style.fill(style.BG)
    # Not under the last row: a row added at the bottom takes that row's look and rules,
    # so nothing else may sit there.
    style.note(ws, f"{In.CODE}3", INPUT["rows_note"].format(last=f"{LAST:,}"), bold=False)
    _type_hints(ws)
    checked(ws, rows(In.DAY), "date", "36526", INPUT["date_error"])
    checked(ws, rows(In.QTY, In.FEE), "decimal", "0", INPUT["number_error"])
    # A word not on the list is kept with a warning, as a pasted or API-written value
    # would be anyway; the check column names a word this language does not have.
    dropdown(ws, rows(In.KIND), written(map(kind_name, Kind)), warn=INPUT["kind_warning"])
    dropdown(ws, rows(In.CUR), written(currencies(ctx.base)), warn=INPUT["currency_warning"])
    if ctx.sample:
        _sample_trades(ws, ctx)


def _trade_cells(ws: Worksheet) -> None:
    """Style every trade row's cells and write the check columns' formulas."""
    centred = {In.KIND, In.CUR}
    for r in range(FIRST, LAST + 1):
        for col in TRADE_INPUTS:
            c = put(ws, f"{col}{r}", None, FORMATS.get(col), kind="input")
            if col in centred:
                c.alignment = Alignment(horizontal="center")
        for col, fmt in CHECK_FORMATS:
            message = col == Check.MESSAGE
            put(ws, f"{col}{r}", None, fmt, color=ALERT if message else None, bold=message)
    # Each reads the calculation sheet only: its code and type are blank for a row that
    # is not a trade yet, so no array of this sheet's height meets one of that sheet's.
    for col, when, source in ((Check.NAME, Tx.CODE, Tx.NAME), (Check.NET_KRW, Tx.KIND, Tx.NET_KRW),
                              (Check.REALIZED_KRW, Tx.KIND, Tx.REALIZED_KRW)):  # fmt: skip
        on, tx = (layout.column(Sheet.TRADES, c, FIRST) for c in (when, source))
        headed(ws, col, arr(f'IF({on}="",,{tx})'))
    # A buy's or a sale's gross amount (its typed total before fees, #47) over its quantity,
    # so a price per share typed into the amount shows at a glance.
    kind, gross, qty = (layout.column(Sheet.TRADES, c, FIRST) for c in (Tx.KIND, Tx.GROSS,
                                                                         Tx.QTY))  # fmt: skip
    trade = f'(({kind}="{k(Kind.BUY)}")+({kind}="{k(Kind.SELL)}"))'
    headed(ws, Check.UNIT, arr(f'IF({kind}="",,IF({trade}>0,IFERROR({gross}/{qty},""),""))'))
    headed(ws, Check.MESSAGE, _check_message())
    # A row valued at today's rate is noted, not warned of (#47): grey, not red. It stays
    # bold: openpyxl writes no "not bold" into a conditional format.
    msg, end = f"{Check.MESSAGE}{FIRST}", INPUT["converted_end"]
    grey = f'OR(${msg}="{INPUT["at_today"]}",RIGHT(${msg},{len(end)})="{end}")'
    ws.conditional_formatting.add(
        f"{msg}:{Check.MESSAGE}{LAST}", style.when(grey, Font(color=style.MUTED))
    )
    style.updown(ws, f"{Check.REALIZED_KRW}{FIRST}:{Check.REALIZED_KRW}{LAST}")


def _sample_trades(ws: Worksheet, ctx: Build) -> None:
    """Write the sample trades, in written or shuffled order."""
    for i, t in enumerate(sample.rows(ctx.shuffle, ctx.example.trades)):
        r = FIRST + i
        values = (t.day, t.account, kind_name(t.kind), t.code, t.currency, t.quantity,
                  t.amount, t.fee, t.to_account, t.memo)  # fmt: skip
        for col, value in zip(TRADE_INPUTS, values, strict=True):
            if value is not None:
                ws[f"{col}{r}"].value = value


def _type_hints(ws: Worksheet) -> None:
    """Brighten the cells a row's type needs while empty; dim those it does not use."""
    c5 = f"${In.KIND}{FIRST}"
    # A conditional format reaches another sheet only through INDIRECT.
    code5 = layout.kind_code(c5, f'INDIRECT("{text(layout.KIND_ALIASES.ref())}")')

    def is_(*kinds: Kind) -> str:
        return "OR(" + ",".join(f'{code5}="{k(x)}"' for x in kinds) + ")"

    not_stock = is_(Kind.DEPOSIT, Kind.WITHDRAWAL, Kind.INTEREST)
    dim = (Font(color=style.DIM_FG), style.fill(style.DIM_BG))
    need = style.fill(style.NEED_BG)
    hints: list[tuple[str, str | None, str | None]] = [
        (In.DAY, None, f'{c5}<>""'),
        (In.CODE, not_stock, is_(Kind.BUY, Kind.SELL, Kind.DIVIDEND, Kind.SPLIT, Kind.FX_BUY,
                                 Kind.FX_SELL)),
        (In.CUR, is_(Kind.SPLIT), None),
        (In.QTY, is_(Kind.DEPOSIT, Kind.WITHDRAWAL, Kind.DIVIDEND, Kind.INTEREST),
         is_(Kind.BUY, Kind.SELL, Kind.FX_BUY, Kind.FX_SELL, Kind.SPLIT)),
        (In.AMOUNT, is_(Kind.SPLIT), f'AND({c5}<>"",{code5}<>"{k(Kind.SPLIT)}")'),
        (In.FEE, is_(Kind.DEPOSIT, Kind.WITHDRAWAL, Kind.SPLIT), None),
    ]  # fmt: skip
    for col, unused, needed in hints:
        rng = f"{col}{FIRST}:{col}{LAST}"
        if needed:
            rule = style.when(f'AND({needed},${col}{FIRST}="")', fill=need)
            ws.conditional_formatting.add(rng, rule)
        if unused:
            ws.conditional_formatting.add(rng, style.when(unused, *dim))


def _tickers(ws: Worksheet, ctx: Build) -> None:
    """The ticker settings table, keyed by the code typed in its first column."""
    style.note(ws, f"{Set.CODE}3", INPUT["tickers"], INPUT_FG)
    style.header(ws, 4, column_index_from_string(Set.CODE), INPUT_TICKER_HEADS, height=56)
    for r in range(FIRST, TICKER_LAST + 1):
        for col in SETTING_INPUTS:
            centre = "center" if col == Set.CLASS else None
            put(ws, f"{col}{r}", None, SETTING_FORMATS.get(col), kind="input", align=centre)
        put(ws, f"{Set.CHECK}{r}", None, color=ALERT, bold=True)
    classes = f"{Set.CLASS}{FIRST}:{Set.CLASS}{TICKER_LAST}"
    dropdown(ws, classes, written(map(class_name, AssetClass)), strict=False)
    headed(ws, Set.CHECK, _setting_check())
    if ctx.sample:
        for i, setting in enumerate(ctx.example.settings):
            for col, value in zip(SETTING_INPUTS, setting, strict=True):
                if value is not None:
                    ws[f"{col}{FIRST + i}"].value = value
    _found(ws)


def _setting_check() -> str:
    """A settings row's note: values with no code, its code typed twice, or found in no trade."""
    t = INPUT
    keys = normal_code(f"${Set.CODE}${FIRST}:${Set.CODE}${TICKER_LAST}")
    values = ",".join(f"${c}${FIRST}:${c}${TICKER_LAST}"
                      for c in (Set.NAME, Set.CLASS, Set.TARGET, Set.MANUAL))  # fmt: skip
    held = rows_on(Sheet.HOLDINGS, Hold.CODE, FIRST, SLOT_LAST)
    return arr(
        f"LET(k,{keys},MAP(k,{values},LAMBDA(x,nm,cl,tg,mp,"
        f'IF(x="",IF(nm&cl&tg&mp="",,"{t["need_code"]}"),'
        f'IF(SUMPRODUCT(--(k=x))>1,"{t["twice"]}",'
        f'IF(COUNTIF({held},x)=0,"{t["not_traded"]}",""))))))'
    )


def _found(ws: Worksheet) -> None:
    """The codes found in the trades, read-only, and a note where one has no price."""
    style.note(ws, f"{Found.CODE}3", INPUT["found"])
    style.header(ws, 4, column_index_from_string(Found.CODE), INPUT_FOUND_HEADS, height=56)
    for r in range(FIRST, TICKER_LAST + 1):
        put(ws, f"{Found.CODE}{r}", None, bold=True)
        put(ws, f"{Found.CHECK}{r}", None, color=ALERT, bold=True)
    codes = rows_on(Sheet.HOLDINGS, Hold.CODE, FIRST, SLOT_LAST)
    headed(ws, Found.CODE, arr(f'IF({codes}="",,{codes})'))
    price, cur, written, google = (
        rows_on(Sheet.HOLDINGS, col, FIRST, SLOT_LAST)
        for col in (Hold.PRICE, Hold.CUR, Hold.CUR_SET, Hold.GF_CUR)
    )
    # The currency unknown or guessed first (#38), then a missing price.
    guessed = f'IF(({written}="")*({google}="")>0,"{INPUT["guessed"]}"&{cur}&"  ","")'
    note = (
        f'IF({cur}="","{INPUT["need_currency"]}",{guessed}&IF({price}=0,"{INPUT["no_quote"]}",""))'
    )
    headed(ws, Found.CHECK, arr(f'IF({codes}="",,{note})'))


def _settings(ws: Worksheet, ctx: Build) -> None:
    label = layout.SETTINGS_LABEL_COL
    style.note(ws, f"{label}3", INPUT["settings"], INPUT_FG)
    style.header(ws, 4, column_index_from_string(label), INPUT_SETTINGS_HEADS, height=56)
    values = ((layout.GOAL, "goal", sample.GOAL),
              (layout.CONTRIBUTION, "contribution", sample.NEXT_CONTRIBUTION))  # fmt: skip
    for cell, key, value in values:
        put(ws, f"{label}{cell.row}", INPUT[key])
        put(ws, cell.a1, value if ctx.sample else None, F_KRW, kind="input", align="center")


def build(ctx: Build) -> None:
    ws = ctx[Sheet.INPUT]
    edge = column_index_from_string(layout.GOAL.col)  # the last column in use
    style.paint(ws, LAST, edge + 1)
    style.title(ws, INPUT["title"], INPUT["sub"])
    _trades(ws, ctx)
    _tickers(ws, ctx)
    _settings(ws, ctx)
    style.widths(ws, style.changed(WIDTHS, WIDTHS_EN) if english() else WIDTHS)
    if english():
        ws.row_dimensions[4].height = HEAD_HEIGHT_EN
    for col in In.HIDDEN:  # empty until #72 and #70 fill them
        ws.column_dimensions[col].hidden = True
    ws.freeze_panes = f"{In.DAY}{FIRST}"
    # The trade headings' filter buttons: the date's sorts the rows whole, the way to read
    # the trades by date (#47). Over the trade columns only, so a sort leaves ② and ③ be.
    trades = layout.TRADE_COLS
    ws.auto_filter.ref = f"{trades.first_col}{FIRST - 1}:{trades.last_col}{LAST}"
    style.trim_right(ws, edge, LAST)  # rows below stay open for more trades
