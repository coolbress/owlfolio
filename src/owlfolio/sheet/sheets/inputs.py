"""The input sheet ("입력"): where a person writes the trades.

① trades (A:L, B and D hidden), then each row's check message (M) and a line on what its
type takes (N), one scroll from the trades (#303), then the other automatic columns (O:R)
and the message's code (S, hidden), and nothing else, so that a filter by value hides
only trades; ② and ③ are on the settings sheet (#47). Picking a row's type colours the
cells it needs or may take, and a value in a cell it does not use turns red (`ROLES`). The
automatic columns (M:S) fill from their heading cell, so a sort of the data rows leaves
their formulas in place.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Literal

from openpyxl.styles import Alignment, Border, Font
from openpyxl.utils import column_index_from_string, get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.worksheet import Worksheet

from ... import sample
from ...money import MINOR_UNITS
from ...reference import DUST
from ...trades import SHEET_KINDS, Kind
from .. import layout, style
from ..context import Build
from ..labels import (
    INPUT,
    INPUT_TRADE_HEADS,
    Sheet,
    english,
    guide_line,
    kind_name,
)  # fmt: skip
from ..layout import Check, Cur, Hold, In, Tx
from ..refs import any_of, arr, down, normal_code, text
from ..style import ALERT, F_AMOUNT, F_KRW, F_LOCAL, F_PRICE, F_QTY, INPUT_FG, put
from .trades import CORPORATE

FIRST, LAST = layout.TRADE_FIRST_ROW, layout.TRADE_LAST_ROW
#: The trade headings that wrap are wider by the filter button, which takes about three
#: characters of the cell (seen in Google Sheets, #47): F, G, H, J and K. J's one word,
#: 수수료·세금, broke at 13 beside the button. I is 20 for its middle line, "(매매: 수수료·",
#: beside the button (#285): at 17 the heading took a fourth line.
#: N, the guide column, holds its longest line with the headings' margin (decided 2026-12-05),
#: after M, the check message (#303).
WIDTHS = (13, 8, 10, 12, 15, 19, 17, 13, 20, 16, 14, 18, 36, 51, 18, 12, 13, 12, 12, 2)
#: Wider columns in English, so that a heading's words and a drop-down's choice
#: (`Sell currency`, `Domestic stocks`) with its arrow show whole (#36, #47), each trade
#: heading with the filter button beside it (#47: C, G, H and K); the heading row is
#: taller for its lines (`TRADE_HEAD_HEIGHT_EN`). The guide's longest line, 59 characters,
#: needs 69 by the pixels measured in Google Sheets: at 62 it ran past the column
#: (2026-12-05). I is 25 for "(buy, sell: before" on one line beside the button (#285):
#: at 24 it broke there, and the Amount heading took six lines (seen in Google Sheets,
#: 2026-12-11). G is 20 for "(of the money;" on one line, so the Currency heading takes
#: four (#303, decided 2026-12-11).
WIDTHS_EN = {In.ACCOUNT: 13, In.KIND: 23, In.CUR: 20, In.QTY: 16, In.AMOUNT: 25,
             In.TO_ACCOUNT: 16, Check.UNIT: 13, Check.GUIDE: 69}  # fmt: skip
#: The trade heading row: the Currency and Amount headings hint that a merger, a spin-off
#: and a demerger use them otherwise (#303, decided 2026-12-11), four lines in Korean (56
#: held three) and five in English Amount, 15 a line more.
TRADE_HEAD_HEIGHT = 71
TRADE_HEAD_HEIGHT_EN = 75
#: Input formats; the code is text so 005930 keeps its zeros, and so is an account name.
FORMATS = {In.DAY: "yyyy-mm-dd", In.CODE: "@", In.QTY: F_QTY, In.AMOUNT: F_AMOUNT,
           In.FEE: F_LOCAL, In.TO_ACCOUNT: "@"}  # fmt: skip
CHECK_FORMATS = ((Check.NAME, None), (Check.UNIT, F_PRICE), (Check.NET_KRW, F_KRW),
                 (Check.REALIZED_KRW, '+#,##0;-#,##0;"-"'), (Check.MESSAGE, None),
                 (Check.GUIDE, None), (Check.CODE, None))  # fmt: skip


#: The spacer column right of the message's code, the last in use. Its last-trade-row cell
#: holds one value drawn in the ground's own colour, so an import keeps every styled row
#: above it.
ANCHOR = get_column_letter(column_index_from_string(Check.CODE) + 1)
#: The messages that are notes, grey and code 2, not problems: these whole, and those that
#: end so, after an amount or a part of a share.
NOTES = ("at_today", "same_day", "dup_id", "dup_id_below", "new_to")
NOTE_ENDS = ("dated_end", "converted_end", "fraction_end")


def k(kind: Kind) -> str:
    """The code a typed type word is compared as."""
    return kind.value


#: The trade columns a person writes, in order (`layout.TRADE_COLS`).
TRADE_INPUTS = (In.DAY, In.ACCOUNT, In.KIND, In.CODE, In.CUR, In.QTY, In.AMOUNT, In.FEE,
                In.TO_ACCOUNT, In.MEMO)  # fmt: skip
#: Coloured before a type is chosen; the other trade cells take a colour from the type.
ALWAYS = (In.DAY, In.ACCOUNT, In.KIND)
_STOCK, _FX = (Kind.BUY, Kind.SELL), (Kind.FX_BUY, Kind.FX_SELL)
_NOT_SPLIT = tuple(x for x in SHEET_KINDS if x != Kind.SPLIT)
#: What each type does with each trade cell after the type (#47, decided 2026-12-05), as the
#: calculation reads them: the types that need it, then those that may take it; every
#: other type leaves it unused. The colours and the check's "leave it empty" read it.
ROLES: dict[str, tuple[tuple[Kind, ...], tuple[Kind, ...]]] = {
    In.CODE: (
        (*_STOCK, Kind.DIVIDEND, *_FX, Kind.SPLIT, Kind.RETURN_OF_CAPITAL, *CORPORATE),
        (Kind.TRANSFER,),
    ),
    # A corporate action's Currency is its old stock (#75), so it is needed there.
    In.CUR: (CORPORATE, tuple(x for x in _NOT_SPLIT if x not in CORPORATE)),
    # A transfer (#75) moves shares (code, quantity) or money (amount): either, so both
    # are optional, and the check column says which is missing.
    In.QTY: ((*_STOCK, *_FX, Kind.SPLIT, *CORPORATE), (Kind.TRANSFER,)),
    In.AMOUNT: (tuple(x for x in _NOT_SPLIT if x != Kind.TRANSFER), (Kind.TRANSFER,)),
    In.FEE: ((), (*_STOCK, Kind.DIVIDEND, Kind.INTEREST, *_FX)),
    In.TO_ACCOUNT: ((Kind.TRANSFER,), ()),
    In.MEMO: ((), SHEET_KINDS),
}
#: The check's words for a value typed in a cell its row's type does not use.
NOT_HERE = {In.CODE: "no_code", In.CUR: "no_cur", In.QTY: "no_qty", In.AMOUNT: "no_amount",
            In.FEE: "no_fee", In.TO_ACCOUNT: "no_to"}  # fmt: skip


def unused(col: str) -> tuple[Kind, ...]:
    """The types that leave `col` unused."""
    needed, optional = ROLES[col]
    return tuple(x for x in SHEET_KINDS if x not in needed and x not in optional)


def rows(col: str, last_col: str | None = None) -> str:
    """The styled trade rows of `col` (to `last_col`), as a plain range."""
    return f"{col}{FIRST}:{last_col or col}{LAST}"


def box(col: str) -> str:
    """This sheet's column from the first trade row to its end, so added rows are read too."""
    return down(col, FIRST)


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


def _not_above_zero(x: str) -> str:
    return f"(1-ISNUMBER({x})*({x}>0))"


def _over_parts(kc: str, kind: str, fx: str, between: str) -> tuple[str, str, str, str, str]:
    """The money messages: a withdrawal or a sale beyond what is held, and a buy's shortfall
    converted. Returns `over_kind`, `over`, `over_text`, `short` and `converted`."""
    t = INPUT
    # A withdrawal or a sale of a currency beyond what is held (#47), named with its amount.
    over_col, cur_col = (layout.column(Sheet.TRADES, x, FIRST) for x in (Tx.FX_EXCESS, Tx.CUR))
    # Rounded to cents before it is shown or tested whole: a remainder of 1e-8 showed
    # 700,000.00 KRW (#109).
    over, short = (
        f"ROUND(IFERROR(XLOOKUP(ROW({kind}),ROW({col}),{col},0),0),2)"
        for col in (over_col, layout.column(Sheet.TRADES, Tx.FX_SHORT, FIRST))
    )
    over_cur = f'XLOOKUP(ROW({kind}),ROW({cur_col}),{cur_col},"")'
    # The currency given, by either word, may run out too (#49): its row's CUR is it.
    # A fee pays out as a withdrawal does (#75).
    over_kind = f"({any_of(kc, k(Kind.WITHDRAWAL), k(Kind.FEE), k(Kind.FX_SELL))}+{fx}*{between})"

    def amount_of(x: str) -> str:
        """In the currency held, not the base: cents only when it has them (always above 0)."""
        return f'TEXT({x},IF({x}=INT({x}),"#,###","#,##0.00"))&" "&{over_cur}'

    paid_out = any_of(kc, k(Kind.WITHDRAWAL), k(Kind.FEE))
    over_text = (f'"{t["over_start"]}"&{amount_of(over)}&IF({paid_out},'
                 f'"{t["over_withdrawn"]}",IF({fx}*{between}>0,"{t["over_changed"]}",'
                 f'"{t["over_sold"]}"))')  # fmt: skip
    # A buy's shortfall converted from the base (#47) at its day's rate, or today's when the
    # past rates have none (#50): a note, in grey.
    day_col = layout.column(Sheet.TRADES, Tx.DAY_RATE, FIRST)
    dated = f'ISNUMBER(XLOOKUP(ROW({kind}),ROW({day_col}),{day_col},""))'
    converted = f'{amount_of(short)}&IF({dated},"{t["dated_end"]}","{t["converted_end"]}")'
    return over_kind, over, over_text, short, converted


def _currency_parts(fx: str, corp: str, money: str) -> tuple[str, str]:
    """The messages of a Currency cell: `unrated`, a currency with no rate, and `minor`, a
    minor unit told what to type instead."""
    t = INPUT
    # A Currency value the currency sheet has no rate for counts as 0 (#75, decided
    # 2026-12-08), looked up as the calculation reads it: an exchange's money trimmed, any
    # other as typed. A corporate action's is its old stock.
    typed_cur = box(In.CUR)
    rates = layout.column(Sheet.CURRENCIES, Cur.CODE, layout.CURRENCY_FIRST_ROW, Cur.RATE)
    # `fx` is already a TRUE or FALSE, so it is the `IF`'s condition as it is (#269).
    rate = (f"IFERROR(VLOOKUP(IF({fx},{money},{typed_cur}),{rates},"
            f"{layout.nth(Cur.CODE, Cur.RATE)},FALSE),0)")  # fmt: skip
    unrated = f'({typed_cur}<>"")*(1-{corp})*({rate}=0)'
    # A minor unit of the table in the Currency cell (#93): told what to type instead, built
    # from the table, "" for any other value. A corporate action's cell is its old stock.
    # `corp` is already a TRUE or FALSE, so it becomes a number before it meets the 0.
    typed_unit = f'IF((1-{corp})>0,UPPER(TRIM({typed_cur})),"")'
    minor = '""'
    for unit, major, _ in reversed(MINOR_UNITS):
        words = f'"{unit}{t["minor_a"]}{major}{t["minor_b"]}{major}{t["minor_c"]}"'
        minor = f'IF(EXACT({typed_unit},"{unit}"),{words},{minor})'
    return unrated, minor


def _mixed_parts(cd: str, fx: str, corp: str, money: str) -> tuple[str, str]:
    """`unknown`, a row left out of the totals for its code's unknown currency, and `mixed`,
    a row whose currency differs from its code's."""
    t = INPUT
    # A row left out of the totals because its currency is unknown (#38).
    # The trade calculation's own test (`trades._pulled`): the same code key and range.
    curs = layout.column(Sheet.HOLDINGS, Hold.CODE, layout.HOLDING_FIRST_ROW, Hold.CUR)
    known = f'IFERROR(VLOOKUP({cd},{curs},{layout.nth(Hold.CODE, Hold.CUR)},FALSE),"")'
    unknown = f'(1-{fx})*({cd}<>"")*({known}="")*(1-{corp})'
    # A code is counted in the currency on its bottom row that has one (#293): a row whose
    # own differs, compared as the holdings read it (trimmed, any case), is told that one.
    # An exchange's and a corporate action's Currency is no code's money.
    written_curs = layout.column(Sheet.HOLDINGS, Hold.CODE, layout.HOLDING_FIRST_ROW,
                                 Hold.CUR_SET)  # fmt: skip
    counted = (f"UPPER(TRIM(IFERROR(VLOOKUP({cd},{written_curs},"
               f'{layout.nth(Hold.CODE, Hold.CUR_SET)},FALSE),"")))')  # fmt: skip
    mixed = (f'IF((1-{fx})*(1-{corp})*({cd}<>"")*({money}<>"")*({counted}<>"")'
             f'*({money}<>{counted})>0,'
             f'"{t["mixed_start"]}"&{counted}&"{t["mixed_end"]}",')  # fmt: skip
    return unknown, mixed


def _transfer_parts(kc: str, code: str, qty: str, amount: str) -> tuple[str, str, str, str]:
    """A transfer (#75): both accounts, then shares (a code) or money, above zero. Returns
    `move`, `shares`, `cash_move` and the message `transfer`."""
    t = INPUT
    move = f'({kc}="{k(Kind.TRANSFER)}")'
    sender, receiver = (f"TRIM({box(x)})" for x in (In.ACCOUNT, In.TO_ACCOUNT))
    shares, cash_move = f'{move}*({code}<>"")', f'{move}*({code}="")'
    qty_alone = f'{cash_move}*({qty}<>"")'
    transfer = (f'IF({move}*({sender}="")>0,"{t["need_account"]}",'
                f'IF({move}*({receiver}="")>0,"{t["need_to"]}",'
                f'IF({move}*({receiver}={sender})>0,"{t["same_to"]}",'
                f'IF({qty_alone}*({amount}="")>0,"{t["need_code"]}",'
                f'IF({qty_alone}>0,"{t["no_qty"]}",'
                f'IF({shares}*({amount}<>"")>0,"{t["no_amount"]}",')  # fmt: skip
    return move, shares, cash_move, transfer


def _moved_parts(kind: str) -> tuple[str, str]:
    """`moved_short`, 1 where the sending account had too few shares, and `new_to`, the
    account a row moved to when no other row names it. Both are looked up by row, as `held`."""
    moved_col, to_col, names = (
        layout.column(Sheet.TRADES, x, FIRST) for x in (Tx.MOVED_SHORT, Tx.MOVED_TO, Tx.ACCOUNT)
    )
    moved_short = f"IFERROR(XLOOKUP(ROW({kind}),ROW({moved_col}),{moved_col},0),0)"
    moved_to = f'IFERROR(XLOOKUP(ROW({kind}),ROW({to_col}),{to_col},""),"")'
    new_to = f'LET(m,{moved_to},(m<>"")*(COUNTIF({names},m)=0)*(COUNTIF({to_col},m)=1))'
    return moved_short, new_to


def _corporate_text(corp: str, merger: str, ratio: str, cd: str, money: str,
                    amount: str) -> tuple[str, str, str]:  # fmt: skip
    """The messages of a corporate action (#75): `old_stock`, `corporate_amount` and
    `bare_old`."""
    t = INPUT
    old_stock = (f'IF({corp}*({box(In.CUR)}="")>0,"{t["need_old"]}",'
                 f'IF({corp}*({cd}={money})>0,"{t["same_old"]}",')  # fmt: skip
    # A ratio above 1 is a percentage, so above 100 it is more than a whole.
    corporate_amount = (
        f'IF({merger}*{_not_above_zero(amount)}>0,"{t["need_given"]}",'
        f'IF({ratio}*({amount}="")>0,"{t["need_ratio"]}",'
        f"IF({ratio}*({_not_above_zero(amount)}+IFERROR(({amount}>100)*1,0))>0,"
        f'"{t["bad_ratio"]}",'
    )
    # An old code typed as bare digits: the cell is no text cell, so its zeros are gone.
    old = f"TRIM({box(In.CUR)})"
    bare_old = (f'IF({corp}*REGEXMATCH({old}&"","^[0-9]{{1,6}}$")>0,'
                f'"{t["bare_code_start"]}KRX:"&IFERROR(TEXT(VALUE({old}),"000000"),"")'
                f'&"{t["bare_code_end"]}",')  # fmt: skip
    return old_stock, corporate_amount, bare_old


def _corporate_held(kind: str, corp: str, merger: str, amount: str) -> tuple[str, str, str]:
    """What a corporate action does to the old shares: `not_held`, `gave_less` and `part`."""
    # The old shares the row gave up (`trades._corporate`): no number where none is held.
    # A date that is no number has no place in the order, so it says nothing of holdings.
    gone_col = layout.column(Sheet.TRADES, Tx.CORP_GONE, FIRST)
    gone = f'IFERROR(XLOOKUP(ROW({kind}),ROW({gone_col}),{gone_col},""),"")'
    not_held = f"{corp}*IFERROR(ISNUMBER(INT({box(In.DAY)}))*1,0)*(1-ISNUMBER({gone}))"
    gave_less = f"{merger}*IFERROR(({amount}-{gone}>={DUST})*1,0)"
    # The old shares a demerger leaves its account short of a whole one: what it held is
    # the part given up over the ratio. Paid for in cash, it is written as a Sell.
    left = f"LET(p,IF({amount}>1,{amount}/100,{amount}),ROUND({gone}*(1-p)/p,8))"
    part = f"IFERROR(LET(l,{left},ROUND(l-INT(l),8)),0)"
    return not_held, gave_less, part


def _check_message() -> str:
    """The first problem with a trade row, as words in its check column."""
    t = INPUT
    day, kind, code, qty, amount = (box(c) for c in (In.DAY, In.KIND, In.CODE, In.QTY, In.AMOUNT))
    kc = "kc"  # the row's type as its code, named by the LET below
    # A corporate action (#75): Code is the new stock, Currency the old one.
    merger, demerger = (f'({kc}="{k(x)}")' for x in (Kind.MERGER, Kind.DEMERGER))
    ratio = any_of(kc, k(Kind.SPIN_OFF), k(Kind.DEMERGER))
    corp = any_of(kc, k(Kind.MERGER), k(Kind.SPIN_OFF), k(Kind.DEMERGER))
    need_code = any_of(kc, k(Kind.BUY), k(Kind.SELL), k(Kind.DIVIDEND), k(Kind.SPLIT),
                       k(Kind.RETURN_OF_CAPITAL), k(Kind.MERGER), k(Kind.SPIN_OFF),
                       k(Kind.DEMERGER))  # fmt: skip
    # A Quantity that must be above zero; a split's may be below (a reverse split), not 0.
    above_zero = any_of(kc, k(Kind.BUY), k(Kind.SELL), k(Kind.FX_BUY), k(Kind.FX_SELL))
    fx = any_of(kc, k(Kind.FX_BUY), k(Kind.FX_SELL))
    # A value in a cell the type does not use (#47), the leftmost one named.
    not_here = "".join(
        f'IF({any_of(kc, *(k(x) for x in unused(col)))}*({box(col)}<>"")>0,"{t[key]}",'
        for col, key in NOT_HERE.items()
    )
    # The calculation sheet may be shorter than this one once rows are added here, and
    # arrays of different heights do not combine: its value is looked up by row instead.
    held_col = layout.column(Sheet.TRADES, Tx.HELD, FIRST)
    held = f'XLOOKUP(ROW({kind}),ROW({held_col}),{held_col},"")'
    today_col = layout.column(Sheet.TRADES, Tx.AT_TODAY, FIRST)
    # An error there (an amount typed as text) leaves the note out, not shows the error.
    at_today = f"IFERROR(XLOOKUP(ROW({kind}),ROW({today_col}),{today_col},0),0)"
    same_col = layout.column(Sheet.TRADES, Tx.SAME_DAY, FIRST)
    same_day = f"IFERROR(XLOOKUP(ROW({kind}),ROW({same_col}),{same_col},0),0)"
    # The hidden Order column: blank, or a whole number from 1 to 99 (#47 piece 11a, #72);
    # anything else is red here, as a pasted value passes the cell's rule.
    order, ids = box(In.ORDER), box(In.ID)
    whole = "IFERROR(ISNUMBER(o)*(o>=1)*(o<=99)*(o=INT(o)),0)"
    bad_order = f'LET(o,{order},(o<>"")*(1-{whole}))'
    # An exchange's code is the currency bought or sold; its money the base (#47), or
    # another foreign currency (#49), which it then gives or receives.
    base, money = layout.BASE.ref(), f"UPPER(TRIM({box(In.CUR)}))"
    between = f'({money}<>"")*({money}<>{base})'
    over_kind, over, over_text, short, converted = _over_parts(kc, kind, fx, between)
    typed = f"TRIM({code})"
    unrated, minor = _currency_parts(fx, corp, money)
    cd = normal_code(code)
    unknown, mixed = _mixed_parts(cd, fx, corp, money)
    not_currency = f'(1-REGEXMATCH({cd}&"","^[A-Z]{{3}}$"))'
    # A Sell currency between two foreign currencies receives its amount less its fee:
    # nothing, and it is left out (`reference.between`). Text there is not this message's.
    receives_none = (f'{fx}*{between}*({kc}="{k(Kind.FX_SELL)}")'
                     f"*IFERROR(({amount}-{box(In.FEE)}<=0)*1,0)")  # fmt: skip
    move, shares, cash_move, transfer = _transfer_parts(kc, code, qty, amount)
    moved_short, new_to = _moved_parts(kind)
    old_stock, corporate_amount, bare_old = _corporate_text(corp, merger, ratio, cd, money, amount)
    not_held, gave_less, part = _corporate_held(kind, corp, merger, amount)
    return (
        f"=ARRAYFORMULA(LET({kc},{layout.kind_code(kind)},"
        f'IF({kind}="",,IF({kc}="","{t["unknown_kind"]}",IF({day}="","{t["need_date"]}",'
        f'IF({bad_order}>0,"{t["bad_order"]}",'
        f"{not_here}"
        f'IF((1-{fx})*REGEXMATCH({typed}&"","^[0-9]{{6}}$")>0,'
        f'"{t["bare_code_start"]}KRX:"&{typed}&"{t["bare_code_end"]}",'
        f'IF({need_code}*({code}="")>0,"{t["need_code"]}",'
        f"{bare_old}"
        f'IF({unknown}>0,"{t["need_currency"]}",'
        f'IF({fx}*{not_currency}>0,"{t["fx_currency"]}",'
        f'IF({fx}*({cd}={base})>0,{base}&"{t["fx_base"]}",'
        # #49: the code is its money, both foreign; then money that is no currency.
        f'IF({fx}*({cd}={money})>0,"{t["same_code"]}",'
        f'IF({fx}*{between}*(1-REGEXMATCH({money},"^[A-Z]{{3}}$"))>0,"{t["need_currency"]}",'
        f"{transfer}"
        f"{old_stock}"
        f"IF(({above_zero}+{shares}+{corp})*{_not_above_zero(qty)}"
        f'+({kc}="{k(Kind.SPLIT)}")*(1-ISNUMBER({qty})*({qty}<>0))>0,'
        f'"{t["need_qty"]}",'
        f"{corporate_amount}"
        f'IF(({kc}<>"{k(Kind.SPLIT)}")*(1-{move})*({amount}="")'
        f"+{cash_move}*{_not_above_zero(amount)}+{receives_none}>0,"
        f'"{t["need_amount"]}",'
        f'IF(ISNUMBER({held})*({held}<0)>0,"{t["short"]}",'
        # A sale's own words (#75): the same column marks it and a transfer.
        f'IF({moved_short}=1,IF({kc}="{k(Kind.SELL)}","{t["sold_short"]}","{t["moved_short"]}"),'
        f'IF({not_held}>0,"{t["old_not_held"]}",'
        f'IF({gave_less}>0,"{t["sold_short"]}",'
        # Before the money messages: money in such a currency runs short because of it.
        f"{mixed}"
        f'IF({minor}<>"",{minor},'
        f'IF({unrated}>0,"{t["unrated"]}",'
        f"IF({over_kind}*({over}>0)>0,{over_text},"
        # Not a problem, a note, in grey (`_trade_cells`): any red message comes first.
        f"IF({short}>0,{converted},"
        # The same-day note before the rate-today one: a sale of all the currency held
        # would be valued at the rate today only because the day's buy was not counted
        # first, so numbering the rows is what to do there.
        f'IF({same_day}=1,"{t["same_day"]}",'
        f'IF({at_today}=1,"{t["at_today"]}",'
        f'IF({demerger}*({part}>0)>0,"{t["fraction_start"]}"&{part}&"{t["fraction_end"]}",'
        # A To account no other row names (#75, decided 2026-12-07): a new one, or a typo.
        f'IF({new_to}>0,"{t["new_to"]}",'
        # An ID on two rows or more (#70): the last note, so any red message or other grey
        # one shows first. A blank ID is none. This check reads the ID column; no
        # calculation does. Below the block (#385), where the app writes nothing, the row
        # is told to move in: the block's last row is the anchor cell, which a row inserted
        # above it moves down, as it does the named ranges.
        f'IF(({ids}<>"")*(COUNTIF({ids},{ids})>1)>0,'
        f'IF(ROW({ids})>ROW(${ANCHOR}${LAST}),"{t["dup_id_below"]}","{t["dup_id"]}"),"")'
        + ")"
        * (40 + len(NOT_HERE))
    )


def _guide_line() -> str:
    """What the row's type takes in each coloured cell, one line from the word table
    (`labels.guide_line`, #47); empty until a type is chosen or for a word not on the list."""
    kind = box(In.KIND)
    lines = "".join(f'IF(kc="{k(x)}","{text(guide_line(x))}",' for x in SHEET_KINDS)
    close = ")" * len(SHEET_KINDS)
    return arr(f'LET(kc,{layout.kind_code(kind)},IF({kind}="",,{lines}""{close}))')


def _check_code() -> str:
    """The message's code (#153): empty with no message, 2 for a note, 1 for any other, an
    error shown there included."""
    notes = [f'(m="{INPUT[key]}")' for key in NOTES]
    notes += [f'(RIGHT(m,{len(INPUT[key])})="{INPUT[key]}")' for key in NOTE_ENDS]
    grey = "+".join(notes)
    return arr(f'LET(m,{box(Check.MESSAGE)},IF(ISERROR(m),1,IF(m="",,IF({grey}>0,2,1))))')


def _blocked_notice() -> str:
    """Which automatic columns a value has blocked (#398).

    A column is one array formula in its heading cell; a value in a cell of its result area
    keeps it from spreading, and the heading cell then reads as an error. The columns are
    named by their letters, the hidden one as such, since its cells are not in sight; the cell
    is empty while none is blocked.
    """
    t = INPUT
    heads = FIRST - 1
    named = [
        (col, f"{col}{' ' + t['hidden_col'] if col == Check.CODE else ''}")
        for col in (
            Check.MESSAGE,
            Check.GUIDE,
            Check.NAME,
            Check.UNIT,
            Check.NET_KRW,
            Check.REALIZED_KRW,
            Check.CODE,
        )
    ]
    found = ",".join(f'IF(ISERROR(${col}${heads}),"{shown}","")' for col, shown in named)
    return (
        f'=LET(b,TEXTJOIN(", ",TRUE,{found}),IF(b="","","{t["blocked"]}"&b&"{t["blocked_end"]}"))'
    )


def _trades(ws: Worksheet, ctx: Build) -> None:
    style.note(ws, "A3", INPUT["trades"], INPUT_FG)
    # Over the first automatic column, the check message's (#303): what the columns are, and
    # that nothing is typed or pasted into them (#398). The next cell names the blocked ones.
    style.note(ws, f"{Check.MESSAGE}3", INPUT["check"])
    style.note(ws, layout.BLOCKED_NOTICE.a1, _blocked_notice(), ALERT)
    style.header(ws, 4, 1, INPUT_TRADE_HEADS, height=TRADE_HEAD_HEIGHT)
    _trade_cells(ws)
    anchor = put(ws, f"{ANCHOR}{LAST}", ".", color=style.BG, border=Border())
    anchor.fill = style.fill(style.BG)
    # Not under the last row: a row added at the bottom takes that row's look and rules,
    # so nothing else may sit there.
    style.note(ws, f"{In.CODE}3", INPUT["rows_note"].format(last=f"{LAST:,}"), bold=False)
    _type_hints(ws)
    checked(ws, rows(In.DAY), "date", "36526", INPUT["date_error"])
    # No rule on Quantity (#75, 2026-12-08): a reverse split is below zero, and the check
    # column names a wrong one, which a paste or the app's write would carry past a rule.
    checked(ws, rows(In.AMOUNT, In.FEE), "decimal", "0", INPUT["number_error"])
    # The hidden Order column takes a whole number from 1 to 99 (#72), or nothing.
    order = DataValidation(type="whole", operator="between", formula1="1", formula2="99",
                           allow_blank=True)  # fmt: skip
    order.error, order.errorTitle, order.showErrorMessage = (INPUT["order_error"],
                                                             INPUT["retry"], True)  # fmt: skip
    order.add(rows(In.ORDER))
    ws.add_data_validation(order)
    # A word not on the list is kept with a warning, as a pasted or API-written value
    # would be anyway; the check column names a word this language does not have.
    dropdown(ws, rows(In.KIND), written(map(kind_name, SHEET_KINDS)), warn=INPUT["kind_warning"])
    # No list on Currency (#75, decided 2026-12-08): Google Sheets marks every value off a
    # list, a corporate action's old stock included. The check column speaks instead.
    if ctx.sample:
        _sample_trades(ws, ctx)


def _trade_cells(ws: Worksheet) -> None:
    """Style every trade row's cells and write the check columns' formulas."""
    centred = {In.KIND, In.CUR}
    for r in range(FIRST, LAST + 1):
        for col in TRADE_INPUTS:
            c = put(ws, f"{col}{r}", None, FORMATS.get(col), kind="input")
            # Every row needs these; the type colours the others (`_type_hints`).
            c.fill = style.fill(style.NEEDED_BG if col in ALWAYS else style.BG)
            if col in centred:
                c.alignment = Alignment(horizontal="center")
        # The hidden ID is text, so an ID such as 421e24 or 00012345 stays text (#70).
        put(ws, f"{In.ID}{r}", None, "@", kind="input").fill = style.fill(style.BG)
        for col, fmt in CHECK_FORMATS:
            message = col == Check.MESSAGE
            color = ALERT if message else style.MUTED if col == Check.GUIDE else None
            put(ws, f"{col}{r}", None, fmt, color=color, bold=message)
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
    headed(ws, Check.GUIDE, _guide_line())
    headed(ws, Check.CODE, _check_code())
    # A row valued at today's rate is noted, not warned of (#47): grey, not red. It stays
    # bold: openpyxl writes no "not bold" into a conditional format.
    msg = f"{Check.MESSAGE}{FIRST}"
    notes = [f'${msg}="{INPUT[key]}"' for key in NOTES]
    notes += [f'RIGHT(${msg},{len(INPUT[key])})="{INPUT[key]}"' for key in NOTE_ENDS]
    grey = f"OR({','.join(notes)})"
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
        if t.order is not None:  # the hidden Order column (#47 piece 11a)
            ws[f"{In.ORDER}{r}"].value = t.order
        if t.id is not None:  # the hidden ID column (#70)
            ws[f"{In.ID}{r}"].value = t.id


def _type_hints(ws: Worksheet) -> None:
    """Colour each cell by what its row's type does with it (`ROLES`, #47): needed is a
    bright navy, amber while empty; optional is quieter (#289); unused has the ground's colour,
    red with red text once a value is typed in it. The conditions do not overlap, so the
    order of the rules does not matter."""
    c5 = f"${In.KIND}{FIRST}"
    # A conditional format reaches another sheet only through INDIRECT.
    code5 = layout.kind_code(c5, f'INDIRECT("{text(layout.KIND_ALIASES.ref())}")')

    def is_(kinds: Iterable[Kind]) -> str:
        return "OR(" + ",".join(f'{code5}="{k(x)}"' for x in kinds) + ")"

    def add(col: str, formula: str, fill: str, font: Font | None = None) -> None:
        ws.conditional_formatting.add(rows(col), style.when(formula, font, style.fill(fill)))

    add(In.DAY, f'AND({c5}<>"",${In.DAY}{FIRST}="")', style.NEED_BG)
    for col, (needed, optional) in ROLES.items():
        cell = f"${col}{FIRST}"
        if wrong := unused(col):
            add(col, f'AND({is_(wrong)},{cell}<>"")', style.WRONG_BG, Font(color=ALERT))
        if needed:
            add(col, f'AND({is_(needed)},{cell}="")', style.NEED_BG)
            add(col, f'AND({is_(needed)},{cell}<>"")', style.NEEDED_BG)
        if optional:
            add(col, is_(optional), style.OPTIONAL_BG)


def build(ctx: Build) -> None:
    ws = ctx[Sheet.INPUT]
    edge = column_index_from_string(ANCHOR)  # the last column in use
    style.paint(ws, LAST, edge + 1)
    style.title(ws, INPUT["title"], INPUT["sub"])
    _trades(ws, ctx)
    style.widths(ws, style.changed(WIDTHS, WIDTHS_EN) if english() else WIDTHS)
    if english():
        ws.row_dimensions[4].height = TRADE_HEAD_HEIGHT_EN
    # The order a person may type (#72), the ID the app writes (#70), and the check's code,
    # which the app reads by name (#153).
    for col in (*In.HIDDEN, Check.CODE):
        ws.column_dimensions[col].hidden = True
    ws.freeze_panes = f"{In.DAY}{FIRST}"
    # The trade headings' filter buttons: the date's sorts the rows whole, the way to read
    # the trades by date (#47). Over the trade columns only: the checks beside fill from
    # their headings.
    trades = layout.TRADE_COLS
    ws.auto_filter.ref = f"{trades.first_col}{FIRST - 1}:{trades.last_col}{LAST}"
    style.trim_right(ws, edge, LAST)  # rows below stay open for more trades
