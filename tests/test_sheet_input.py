"""The input sheet ("입력"): its stored digest, and no demand for date order.

The digest covers its values, formulas, data validations and conditional
formats; the sample build adds the example trades, names, targets and settings.
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

import pytest
from openpyxl.utils import column_index_from_string
from openpyxl.worksheet.worksheet import Worksheet

from old_build import KINDS, built_digest, stored_digest
from owlfolio import sample
from owlfolio.sheet import labels, layout, style
from owlfolio.sheet.context import Build, new_build
from owlfolio.sheet.digest import cells
from owlfolio.sheet.labels import INPUT, Sheet, language
from owlfolio.sheet.layout import Check, Found, Hold, In, Set, Tx
from owlfolio.sheet.sheets import inputs, settings
from owlfolio.trades import SHEET_KINDS, Kind, Trade
from shared_builds import Builds
from test_language import CHAR_PX, HANGUL_PX, PAD_PX, WIDTH_PX, WORD_MARGIN, latin_fits


def _input_sheet(ctx: Build) -> None:
    """The input sheet and the settings sheet, where ② and ③ moved (#47)."""
    inputs.build(ctx)
    settings.build(ctx)


@pytest.mark.parametrize("kind", KINDS)
def test_input_sheet_equals_its_stored_digest(kind: str, tmp_path: Path) -> None:
    built = built_digest(_input_sheet, Sheet.INPUT, kind, tmp_path)
    assert built == stored_digest(Sheet.INPUT, kind)


def test_the_order_and_id_columns_are_hidden_and_apart(builds: Builds) -> None:
    """#47: B (order, #72) and D (ID, #70) sit between visible columns, so a sort carries
    them; the sample numbers no day's rows, so B is empty there."""
    ws = builds.read("ko", sample=True)["입력"]
    assert [c for c in "ABCDE" if ws.column_dimensions[c].hidden] == list(In.HIDDEN)
    rows = range(inputs.FIRST, layout.TRADE_LAST_ROW + 1)
    assert [f"{In.ORDER}{r}" for r in rows if ws[f"{In.ORDER}{r}"].value is not None] == []


ID_FORM = re.compile(r"t[0-9A-HJKMNP-TV-Z]{8}")


def test_the_hidden_id_is_text_empty_in_a_blank_build_and_one_per_trade_in_a_sample(
    builds: Builds,
) -> None:
    """#70: the ID column is formatted as text, so 421e24 and 00012345 stay text; a blank
    build holds no ID; a sample build holds one per trade, in the form `t` and 8 base32
    characters, each different, and none below the trades."""
    rows = range(inputs.FIRST, layout.TRADE_LAST_ROW + 1)
    blank = builds.read("ko")["입력"]
    assert {blank[f"{In.ID}{r}"].number_format for r in rows} == {"@"}
    assert [r for r in rows if blank[f"{In.ID}{r}"].value is not None] == []
    filled = builds.read("ko", sample=True)["입력"]
    used = [r for r in rows if filled[f"{In.KIND}{r}"].value]
    given = [filled[f"{In.ID}{r}"].value for r in used]
    assert used
    assert all(ID_FORM.fullmatch(str(i)) for i in given)
    assert len(set(given)) == len(given)
    assert [r for r in rows if r not in used and filled[f"{In.ID}{r}"].value is not None] == []


def test_a_shuffled_sample_keeps_each_id_with_its_trade() -> None:
    """#70: a shuffle moves a trade with its ID, so the sample can show that a sort does."""
    written = sample.rows()
    shuffled = sample.rows(shuffle=1)
    assert [t.id for t in written] == [sample.trade_id(i) for i in range(len(written))]
    assert {t.id: t for t in shuffled} == {t.id: t for t in written}
    assert [t.id for t in shuffled] != [t.id for t in written]


def test_no_calculation_reads_the_hidden_id_column(builds: Builds) -> None:
    """#70: the ID is the app's. No sheet but the input sheet names it in a formula (a
    reference to column D, alone or inside a wider range of the input sheet)."""
    wb = builds.read("ko", sample=True)
    name = "'" + labels.sheet_name(Sheet.INPUT) + "'!"
    reads = re.compile(re.escape(name) + r"\$?(?:[A-C]\$?\d*:\$?[D-Z]|D)\b")
    found = [f"{ws.title}!{c.coordinate}" for ws in wb.worksheets if ws.title != "입력"
             for c in cells(ws)
             if isinstance(c.value, str) and reads.search(c.value)]  # fmt: skip
    assert found == []


#: Each automatic column beside a typed table, and the last row its formula fills.
AUTOMATIC = [(c, layout.TRADE_LAST_ROW) for c in (Check.NAME, Check.UNIT, Check.NET_KRW,
                                                   Check.REALIZED_KRW, Check.MESSAGE)] + [
    (c, layout.TICKER_LAST_ROW) for c in (Set.CHECK, Found.CODE, Found.CHECK)
]  # fmt: skip


@pytest.mark.parametrize(("col", "last"), AUTOMATIC)
def test_automatic_columns_are_filled_from_their_heading(col: str, last: int) -> None:
    """Sorting the data rows cannot carry the formula away: it sits in the heading row.

    Seen in Google Sheets (#34): a sort that included an automatic column moved its
    array formula with its row, leaving the column blank above and misaligned below.
    """
    ctx = new_build(sample=True)
    _input_sheet(ctx)
    ws = ctx[Sheet.SETTINGS if last == layout.TICKER_LAST_ROW else Sheet.INPUT]
    head = ws[f"{col}{inputs.FIRST - 1}"].value
    assert isinstance(head, str)
    assert head.startswith("=VSTACK("), head
    assert ",ARRAYFORMULA(" in head
    assert [r for r in range(inputs.FIRST, last + 1) if ws[f"{col}{r}"].value is not None] == []


def test_the_price_per_unit_is_a_buys_or_sales_gross_over_its_quantity(builds: Builds) -> None:
    """#47: once a buy's amount is its total, a price per share typed there shows here.

    Only Buy and Sell rows get one; every other row's cell stays empty.
    """
    ctx = builds.alone(inputs.build)
    formula = str(ctx[Sheet.INPUT][f"{Check.UNIT}{inputs.FIRST - 1}"].value)
    kind, gross, qty = (layout.column(Sheet.TRADES, c, inputs.FIRST)
                        for c in (Tx.KIND, Tx.GROSS, Tx.QTY))  # fmt: skip
    assert f'IF((({kind}="buy")+({kind}="sell"))>0,IFERROR({gross}/{qty},""),"")' in formula


def _message(builds: Builds) -> str:
    ctx = builds.alone(inputs.build)
    return str(ctx[Sheet.INPUT][f"{Check.MESSAGE}{inputs.FIRST - 1}"].value)


def test_an_exchange_row_says_what_its_code_and_currency_must_be(builds: Builds) -> None:
    """#47: an exchange's code is the currency bought or sold, never the base (#110: the
    message is short for the column). #49 (decided 2026-12-06): one between two foreign
    currencies is counted, so `외화끼리 환전: 아직 안 됨` is gone; one whose code is its
    currency is red, `종목과 통화가 같음: 하나 고치기`, and left out."""
    formula = _message(builds)
    for key in ("fx_currency", "fx_base", "same_code"):
        assert INPUT[key] in formula
    assert "fx_between" not in INPUT
    money = f"UPPER(TRIM({inputs.box(In.CUR)}))"
    assert f'*(UPPER(TRIM({inputs.box(In.CODE)}))={money})>0,"{INPUT["same_code"]}",' in formula


def test_an_exchange_whose_money_is_not_a_currency_asks_for_one(builds: Builds) -> None:
    """#49: the sheet leaves out an exchange whose money is neither blank, the base nor three
    letters; the check column says so with the message a row of unknown currency has."""
    formula = _message(builds)
    money = f"UPPER(TRIM({inputs.box(In.CUR)}))"
    assert f'*(1-REGEXMATCH({money},"^[A-Z]{{3}}$"))>0,"{INPUT["need_currency"]}",' in formula


def test_a_sell_currency_between_foreign_currencies_receiving_nothing_asks_its_amount(
    builds: Builds,
) -> None:
    """#49 (`reference.between`): a Sell currency between two foreign currencies whose amount
    less its fee is not above zero receives nothing and is left out: `금액 필요`."""
    formula = _message(builds)
    amount, fee = inputs.box(In.AMOUNT), inputs.box(In.FEE)
    assert f'(kc="fx_sell")*IFERROR(({amount}-{fee}<=0)*1,0)>0,"{INPUT["need_amount"]}",' in formula


def test_giving_more_than_held_between_foreign_currencies_says_how_much_more(
    builds: Builds,
) -> None:
    """#49 (decided 2026-12-06) follows #47's overdraw: `보유보다 80 USD 더 바꿈` /
    `Over held by 80 USD`, on either word."""
    formula = _message(builds)
    assert f'"{INPUT["over_changed"]}","{INPUT["over_sold"]}")' in formula
    with labels.language("ko"):
        assert labels.INPUT["over_changed"] == " 더 바꿈"
    with labels.language("en"):
        assert labels.INPUT["over_changed"] == ""


def test_a_row_at_the_rate_today_is_noted_in_grey_when_nothing_else_is_wrong(
    builds: Builds,
) -> None:
    """#47: a foreign row valued at the rate today (none of its currency held) is noted,
    not warned of: the message's last branch, read from the calculation's flag, in grey."""
    ctx = builds.alone(inputs.build)
    ws = ctx[Sheet.INPUT]
    formula = str(ws[f"{Check.MESSAGE}{inputs.FIRST - 1}"].value)
    flag, same = (layout.column(Sheet.TRADES, x, inputs.FIRST) for x in (Tx.AT_TODAY,
                                                                          Tx.SAME_DAY))  # fmt: skip
    # The last two branches, notes: every red message comes first. The same-day note
    # (#47 piece 11a) comes before this one, which a same-day sale of all the currency
    # held would show only for the buy not counted first.
    head, tail = formula.split(f'{flag},0),0)=1,"{INPUT["at_today"]}",')
    # The last note of all (#70): an ID on two rows or more, after every other message.
    ids = inputs.box(In.ID)
    # A repeated ID below the block (#385) says to move the row in; inside it, as before. The
    # block's last row is the anchor cell, which moves down when a row is inserted above it.
    anchor = f"${inputs.ANCHOR}${inputs.LAST}"
    dup = (
        f'IF(({ids}<>"")*(COUNTIF({ids},{ids})>1)>0,'
        f'IF(ROW({ids})>ROW({anchor}),"{INPUT["dup_id_below"]}","{INPUT["dup_id"]}"),"")'
    )
    # Before it the demerger's part of a share and the new-account note (#75).
    note, after = tail.split(f'"{INPUT["new_to"]}",')
    assert f'&"{INPUT["fraction_end"]}",IF(LET(m,' in note
    assert after.startswith(dup)
    assert set(after.removeprefix(dup)) == {")"}
    assert head.endswith(f'{same},0),0)=1,"{INPUT["same_day"]}",IF(IFERROR(XLOOKUP(ROW('
                         f"{inputs.box(In.KIND)}),ROW({flag}),")  # fmt: skip
    assert INPUT["short"] in head
    first = f"{Check.MESSAGE}{inputs.FIRST}"
    rules = [r for cf in ws.conditional_formatting if str(cf.sqref).startswith(first)
             for r in cf.rules]  # fmt: skip
    # A buy's shortfall converted (#47) and a demerger's part of a share (#75), also notes.
    that_day, end, part = (INPUT[x] for x in ("dated_end", "converted_end", "fraction_end"))
    grey = (f'OR(${first}="{INPUT["at_today"]}",${first}="{INPUT["same_day"]}",'
            f'${first}="{INPUT["dup_id"]}",${first}="{INPUT["dup_id_below"]}",'
            f'${first}="{INPUT["new_to"]}",'
            f'RIGHT(${first},{len(that_day)})="{that_day}",RIGHT(${first},{len(end)})="{end}",'
            f'RIGHT(${first},{len(part)})="{part}")')  # fmt: skip
    assert [(r.formula, r.dxf.font.color.rgb[-6:]) for r in rules] == [([grey], style.MUTED)]


def test_the_order_column_takes_a_whole_number_from_1_to_99_or_nothing(builds: Builds) -> None:
    """#47 piece 11a (#72): the hidden Order column refuses anything else as it is typed,
    and a value pasted past that rule is red in the check column, right after the date."""
    ctx = builds.alone(inputs.build)
    ws = ctx[Sheet.INPUT]
    rules = [dv for dv in ws.data_validations.dataValidation
             if str(dv.sqref) == inputs.rows(In.ORDER)]  # fmt: skip
    assert [
        (r.type, r.operator, r.formula1, r.formula2, r.allow_blank, r.error) for r in rules
    ] == [("whole", "between", "1", "99", True, INPUT["order_error"])]
    formula = str(ws[f"{Check.MESSAGE}{inputs.FIRST - 1}"].value)
    order = inputs.box(In.ORDER)
    bad = (f'IF(LET(o,{order},(o<>"")*(1-IFERROR(ISNUMBER(o)*(o>=1)*(o<=99)*(o=INT(o)),0)))>0,'
           f'"{INPUT["bad_order"]}",')  # fmt: skip
    assert f'"{INPUT["need_date"]}",{bad}' in formula


def test_a_sample_trades_order_number_is_written_to_the_order_column() -> None:
    """A sample row's Order number goes to the hidden column B (#47 piece 11a); no sample
    has one yet, so a made-up example carries one."""
    ctx = new_build()
    day = ctx.example.trades[0].day
    numbered = Trade(day, "a", Kind.DEPOSIT, amount=1000, order=7)
    ctx.example = ctx.example._replace(trades=(numbered,))
    ctx.sample = True
    inputs._sample_trades(ctx[Sheet.INPUT], ctx)
    assert ctx[Sheet.INPUT][f"{In.ORDER}{inputs.FIRST}"].value == 7
    assert ctx[Sheet.INPUT][f"{In.AMOUNT}{inputs.FIRST}"].value == 1000


def test_a_row_whose_currency_another_row_of_its_code_overrides_names_the_one_counted(
    builds: Builds,
) -> None:
    """#293: a code is counted in the currency on its bottom row that has one (the
    holdings' written currency); a row whose own currency differs, trimmed and in any
    case, is told the one counted, red, before the money messages it causes. A row with
    no currency, an exchange and a corporate action (whose Currency is no money) are not."""
    formula = _message(builds)
    sets = layout.column(Sheet.HOLDINGS, Hold.CODE, layout.HOLDING_FIRST_ROW, Hold.CUR_SET)
    code = f"UPPER(TRIM({inputs.box(In.CODE)}))"
    at = layout.nth(Hold.CODE, Hold.CUR_SET)
    counted = f'UPPER(TRIM(IFERROR(VLOOKUP({code},{sets},{at},FALSE),"")))'
    money = f"UPPER(TRIM({inputs.box(In.CUR)}))"
    mixed = (f'({code}<>"")*({money}<>"")*({counted}<>"")*({money}<>{counted})>0,'
             f'"{INPUT["mixed_start"]}"&{counted}&"{INPUT["mixed_end"]}",')  # fmt: skip
    assert formula.count(mixed) == 1
    shown = formula.index(mixed)
    cond = formula[formula.rindex("IF(", 0, shown) : shown]
    assert cond == ('IF((1-((kc="fx_buy")+(kc="fx_sell")>0))'
                    '*(1-((kc="merger")+(kc="spin_off")+(kc="demerger")>0))*')  # fmt: skip
    assert formula.index(f'"{INPUT["sold_short"]}",{cond}') < shown
    assert shown < formula.index(INPUT["minor_b"]) < formula.index(INPUT["converted_end"])
    assert "mixed_start" not in inputs.NOTES
    assert "mixed_end" not in inputs.NOTE_ENDS


def test_a_buys_shortfall_is_noted_with_its_amount_after_every_red_message(
    builds: Builds,
) -> None:
    """#47: "850 USD 그날 환율로 환전", from the calculation's shortfall and currency,
    rounded to cents before it is shown, as the excess is (#109); `오늘 환율로` only where the
    past rates have none for the row's day (#50)."""
    ctx = builds.alone(inputs.build)
    formula = str(ctx[Sheet.INPUT][f"{Check.MESSAGE}{inputs.FIRST - 1}"].value)
    short = layout.column(Sheet.TRADES, Tx.FX_SHORT, inputs.FIRST)
    assert f"ROW({short}),{short},0),0),2)>0,TEXT(ROUND(" in formula
    assert f'{short},0),0),2)),"#,###","#,##0.00"))&" "&XLOOKUP(' in formula
    dated = layout.column(Sheet.TRADES, Tx.DAY_RATE, inputs.FIRST)
    ends = f'{dated},"")),"{INPUT["dated_end"]}","{INPUT["converted_end"]}"),'
    assert formula.index(INPUT["over_sold"]) < formula.index(ends)
    assert formula.index(ends) < formula.index(INPUT["at_today"])


def test_a_withdrawal_or_a_sale_beyond_what_is_held_names_the_excess(builds: Builds) -> None:
    """#47: "480 USD more than held was sold", from the calculation's excess and currency,
    on a Withdrawal or Sell currency row only; a buy's shortfall is converted instead."""
    ctx = builds.alone(inputs.build)
    formula = str(ctx[Sheet.INPUT][f"{Check.MESSAGE}{inputs.FIRST - 1}"].value)
    over = layout.column(Sheet.TRADES, Tx.FX_EXCESS, inputs.FIRST)
    # Rounded to cents first: a remainder of 1e-8 showed 700,000.00 KRW (#109).
    # #49: and the currency given by an exchange between two foreign currencies.
    # #75: a fee pays out as a withdrawal does.
    assert (
        'IF((((kc="withdrawal")+(kc="fee")+(kc="fx_sell")>0)+((kc="fx_buy")+(kc="fx_sell")>0)*('
    ) in formula
    assert ")*(ROUND(IFERROR(XLOOKUP(ROW(" in formula
    assert f"{over},0),0),2)>0)>0," in formula
    assert f'{over},0),0),2)),"#,###","#,##0.00"))' in formula
    for key in ("over_withdrawn", "over_sold"):
        assert INPUT[key] in formula
    assert formula.index(INPUT["over_sold"]) < formula.index(INPUT["at_today"])


def test_the_heading_formula_shows_the_heading_text(builds: Builds) -> None:
    ctx = builds.alone(inputs.build)
    head = str(ctx[Sheet.INPUT][f"{Check.NET_KRW}{inputs.FIRST - 1}"].value)
    assert head.startswith('=VSTACK("정산금액"&CHAR(10)&"(원)",ARRAYFORMULA(')


def test_a_bare_six_digit_code_is_answered_with_the_form_to_write(builds: Builds) -> None:
    """#35: typing 005930, the row's check says to write KRX:005930.

    It comes right after the missing date and a value in a cell the type does not use (a
    code on a deposit row is to be cleared, not rewritten, #47), before every other
    message, on every row but an exchange's, whose code is a currency (#47).
    """
    ctx = builds.alone(inputs.build)
    formula = str(ctx[Sheet.INPUT][f"{Check.MESSAGE}{inputs.FIRST - 1}"].value)
    c = In.CODE
    code = f"TRIM(${c}$5:INDEX(${c}:${c},ROWS(${c}:${c})))"
    assert (
        f'"{INPUT["no_to"]}",IF((1-((kc="fx_buy")+(kc="fx_sell")>0))*'
        f'REGEXMATCH({code}&"","^[0-9]{{6}}$")>0,'
        f'"KRX:"&{code}&" 처럼 (코스닥 KOSDAQ:)",'  # short for the column (#110)
        'IF(((kc="buy")'  # the row's type as its code (#36)
    ) in formula


def test_a_date_earlier_than_the_row_above_is_not_flagged(builds: Builds) -> None:
    ws = builds.alone(inputs.build)[Sheet.INPUT]
    above = f"${In.DAY}${inputs.FIRST - 1}:"
    assert above not in ws[f"{Check.MESSAGE}{inputs.FIRST - 1}"].value
    for rng in ws.conditional_formatting:
        assert not str(rng.sqref).startswith(f"{In.DAY}{inputs.FIRST + 1}:"), rng.sqref


#: A range that stops at a fixed row, such as `$D$5:$D$1004` or `'거래 계산'!$X$5:$X$1004`.
CLOSED_RANGE = re.compile(r"\$?[A-Z]{1,3}\$?\d+:\$?[A-Z]{1,3}\$?\d+")


@pytest.mark.parametrize("col", [Check.NAME, Check.NET_KRW, Check.REALIZED_KRW, Check.MESSAGE])
def test_a_trade_below_the_styled_rows_reaches_the_automatic_columns(
    col: str, builds: Builds
) -> None:
    """#53: a trade typed in a row added below row 1004 gets its name, amount, gain and check.

    The formulas are read as text (no spreadsheet engine runs here), so what this shows is
    that none of them stops at a fixed row: each range runs to the end of its sheet.
    """
    ctx = builds.alone(inputs.build)
    formula = str(ctx[Sheet.INPUT][f"{col}{inputs.FIRST - 1}"].value)
    # The type alias table is a fixed table, not trade rows (#36).
    assert CLOSED_RANGE.findall(formula.replace(layout.KIND_ALIASES.ref(), "")) == []
    assert "INDEX(" in formula


def test_the_check_finds_a_short_position_by_the_input_row_not_by_sheet_height(
    builds: Builds,
) -> None:
    """The calculation sheet may be shorter than the input sheet: its value is looked up by row."""
    ctx = builds.alone(inputs.build)
    formula = str(ctx[Sheet.INPUT][f"{Check.MESSAGE}{inputs.FIRST - 1}"].value)
    assert "XLOOKUP(ROW(" in formula


@pytest.mark.parametrize("lang", labels.LANGS)
def test_the_new_duplicate_id_note_fits_the_check_column(lang: str, builds: Builds) -> None:
    """The check column is no wider than 36 (252 pixels), and the guide line beside it is full
    once a type is chosen, so a longer message is cut (#385). Measured as `test_language`
    measures: a Hangul syllable 13 pixels, any other character 8, the cell's padding 6."""
    with language(lang):
        ctx = builds.alone(inputs.build)
        room = ctx[Sheet.INPUT].column_dimensions[Check.MESSAGE].width * WIDTH_PX
        for key in ("dup_id", "dup_id_below"):
            text = INPUT[key]
            wide = sum(unicodedata.east_asian_width(c) in "WF" for c in text)
            assert wide * HANGUL_PX + (len(text) - wide) * CHAR_PX + PAD_PX <= room, key


@pytest.mark.parametrize(
    ("lang", "way", "not_way"),
    [
        ("ko", "위에 행 1개 삽입", "'아래에 행 1개 삽입'"),
        ("en", "Insert 1 row above", "Insert 1 row below"),
    ],
)
def test_the_rows_note_names_the_way_that_grows_the_trades_block(
    lang: str, way: str, not_way: str, builds: Builds
) -> None:
    """A row inserted above the block's last row is inside the named ranges, which grow with
    it; one inserted below it is outside them, where the app writes nothing (#385). To be
    seen in Google Sheets: `ROWS(owl_trades)` grows by one and the row keeps the look, the
    dropdowns and the check."""
    with language(lang):
        ctx = builds.alone(inputs.build)
        note = str(ctx[Sheet.INPUT][f"{In.CODE}3"].value)
    assert f"{layout.TRADE_LAST_ROW:,}" in note
    assert way in note
    assert not_way not in note


def test_the_last_trade_row_holds_one_unseen_value_so_google_keeps_every_styled_row(
    builds: Builds,
) -> None:
    """Seen in Google Sheets: with no value on the last styled row, the import cut the sheet
    to 1,000 rows and left rows 222-1000 unstyled; a value on row 1004 kept them all (a guess
    at the cause: Google keeps styled empty rows only above a row that holds a value).
    """
    ws = builds.alone(inputs.build)[Sheet.INPUT]
    last = layout.TRADE_LAST_ROW
    filled = [c for c in ws[last] if c.value is not None]
    assert [c.coordinate for c in filled] == [f"{inputs.ANCHOR}{last}"]
    cell = filled[0]
    assert cell.font.color is not None
    assert cell.font.color.rgb[-6:] == cell.fill.fgColor.rgb[-6:]  # same colour as its ground


def test_nothing_sits_below_the_last_trade_row(builds: Builds) -> None:
    """A row added at the bottom takes the look and rules of the row above it, not a note's."""
    ws = builds.alone(inputs.build, sample=True)[Sheet.INPUT]
    assert ws.max_row == layout.TRADE_LAST_ROW
    below = ws.iter_rows(min_row=layout.TRADE_LAST_ROW + 1)
    assert [c.coordinate for row in below for c in row if c.value is not None] == []


def test_the_choices_and_highlights_still_end_at_the_last_styled_row(builds: Builds) -> None:
    """The limit the note names: validations and conditional formats cannot be open-ended."""
    ws = builds.alone(inputs.build)[Sheet.INPUT]
    last = layout.TRADE_LAST_ROW
    ranges = {str(dv.sqref) for dv in ws.data_validations.dataValidation}
    expected = {f"{In.DAY}5:{In.DAY}{last}", f"{In.KIND}5:{In.KIND}{last}",
                f"{In.AMOUNT}5:{In.FEE}{last}"}  # fmt: skip
    assert expected <= ranges


def test_quantity_takes_a_reverse_splits_minus_and_the_check_column_speaks_instead(
    builds: Builds,
) -> None:
    """#75 (decided 2026-12-08): no rule on Quantity, as a rule
    stops neither a paste nor the app's writes. A split takes any number but 0; a buy, a
    sale, an exchange, a share transfer and a corporate action take one above 0."""
    ws = builds.alone(inputs.build)[Sheet.INPUT]
    columns = {c for dv in ws.data_validations.dataValidation
               for r in dv.sqref.ranges for c in range(r.min_col, r.max_col + 1)}  # fmt: skip
    assert column_index_from_string(In.QTY) not in columns
    check = inputs._check_message()
    above = '((kc="buy")+(kc="sell")+(kc="fx_buy")+(kc="fx_sell")'
    assert above in check
    assert '(kc="split")*(1-ISNUMBER(' in check
    assert '<>0))>0,"수량 필요",' in check


#: What each type does with each cell after the type (#47, decided 2026-12-05): the cells the
#: calculation reads. Needed, optional; every other type leaves the cell unused.
ALL = frozenset(SHEET_KINDS)
CORPORATE = {Kind.MERGER, Kind.SPIN_OFF, Kind.DEMERGER}
NEEDED = {
    In.CODE: {
        Kind.BUY,
        Kind.SELL,
        Kind.DIVIDEND,
        Kind.FX_BUY,
        Kind.FX_SELL,
        Kind.SPLIT,
        Kind.RETURN_OF_CAPITAL,
        *CORPORATE,
    },
    In.CUR: CORPORATE,  # the old stock (#75)
    In.QTY: {Kind.BUY, Kind.SELL, Kind.FX_BUY, Kind.FX_SELL, Kind.SPLIT, *CORPORATE},
    In.AMOUNT: ALL - {Kind.SPLIT, Kind.TRANSFER},
    In.FEE: set(),
    In.TO_ACCOUNT: {Kind.TRANSFER},
    In.MEMO: set(),
}
# A transfer (#75) takes shares (code, quantity) or money (amount).
OPTIONAL = {
    In.CODE: {Kind.TRANSFER},
    In.CUR: ALL - {Kind.SPLIT} - CORPORATE,
    In.QTY: {Kind.TRANSFER},
    In.AMOUNT: {Kind.TRANSFER},
    In.FEE: {Kind.BUY, Kind.SELL, Kind.DIVIDEND, Kind.INTEREST, Kind.FX_BUY, Kind.FX_SELL},
    In.TO_ACCOUNT: set(),
    In.MEMO: ALL,
}
#: The check's words for a value in an unused cell, by column.
NOT_HERE = {In.CODE: "no_code", In.CUR: "no_cur", In.QTY: "no_qty", In.AMOUNT: "no_amount",
            In.FEE: "no_fee", In.TO_ACCOUNT: "no_to"}  # fmt: skip


def kinds_in(formula: str) -> set[Kind]:
    return {x for x in SHEET_KINDS if f'"{x.value}"' in formula}


@pytest.mark.parametrize("col", list(NEEDED))
def test_a_cells_colour_follows_what_the_rows_type_does_with_it(col: str, builds: Builds) -> None:
    """#47 (decided 2026-12-05): after the type, a cell it needs is `NEEDED_BG`, amber
    while empty; one it may take is a quieter shade (#289); one it does not use has no colour,
    and turns red with red text once a value is typed in it."""
    ws = builds.alone(inputs.build)[Sheet.INPUT]
    rules = [r for cf in ws.conditional_formatting if str(cf.sqref) == inputs.rows(col)
             for r in cf.rules]  # fmt: skip
    by_fill: dict[str, list[str]] = {}
    for r in rules:
        by_fill.setdefault(r.dxf.fill.fgColor.rgb[-6:], []).append(r.formula[0])
    assert set(by_fill) <= {style.NEED_BG, style.NEEDED_BG, style.OPTIONAL_BG, style.WRONG_BG}
    assert all(len(f) == 1 for f in by_fill.values())

    def covered(fill: str, empty: str | None) -> set[Kind]:
        if fill not in by_fill:
            return set()
        if empty is not None:
            assert f"${col}{inputs.FIRST}{empty}" in by_fill[fill][0]
        return kinds_in(by_fill[fill][0])

    unused = ALL - NEEDED[col] - OPTIONAL[col]
    assert covered(style.NEED_BG, '=""') == NEEDED[col]
    assert covered(style.NEEDED_BG, '<>""') == NEEDED[col]
    assert covered(style.OPTIONAL_BG, None) == OPTIONAL[col]
    assert covered(style.WRONG_BG, '<>""') == unused
    if unused:
        wrong = next(r for r in rules if r.dxf.fill.fgColor.rgb[-6:] == style.WRONG_BG)
        assert wrong.dxf.font.color.rgb[-6:] == style.ALERT


def test_before_a_type_only_the_date_account_and_type_are_coloured(builds: Builds) -> None:
    ws = builds.alone(inputs.build)[Sheet.INPUT]
    fills = {c: ws[f"{c}{inputs.FIRST}"].fill.start_color.rgb[-6:] for c in inputs.TRADE_INPUTS}
    coloured = {In.DAY, In.ACCOUNT, In.KIND}
    assert fills == {c: style.NEEDED_BG if c in coloured else style.BG for c in fills}
    fonts = {ws[f"{c}{inputs.FIRST}"].font.color.rgb[-6:] for c in inputs.TRADE_INPUTS}
    assert fonts == {style.INPUT_FG}


def contrast(a: str, b: str) -> float:
    """WCAG 2 contrast ratio of two RRGGBB colours."""

    def lum(hex_: str) -> float:
        def ch(v: int) -> float:
            s = v / 255
            return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4

        r, g, b = (ch(int(hex_[i : i + 2], 16)) for i in (0, 2, 4))
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_a_needed_filled_cell_and_an_optional_cell_differ_and_keep_their_text_readable(
    builds: Builds,
) -> None:
    """#289 (decided 2026-12-10 from candidate samples seen in Google Sheets): needed and
    filled is `1E4470`, optional `132132`; before, the two navies looked the same. The
    text on each keeps a contrast of 4.5:1 or more; amber, the ground and red stay."""
    ws = builds.sheet(Sheet.INPUT, inputs.build)
    fills = {r.dxf.fill.fgColor.rgb[-6:] for cf in ws.conditional_formatting
             for r in cf.rules if r.dxf and r.dxf.fill}  # fmt: skip
    assert (style.NEEDED_BG, style.OPTIONAL_BG) == ("1E4470", "132132")
    assert {style.NEEDED_BG, style.OPTIONAL_BG} <= fills
    assert style.NEEDED_BG != style.OPTIONAL_BG
    for fill in (style.NEEDED_BG, style.OPTIONAL_BG):
        assert contrast(style.INPUT_FG, fill) >= 4.5, fill
    assert (style.NEED_BG, style.BG, style.WRONG_BG) == ("4A3600", "0B0B0C", "4A1414")


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_check_names_a_value_in_an_unused_cell_within_its_column(
    lang: str, builds: Builds
) -> None:
    """The check says which cell to leave empty, for exactly the types that do not use it,
    after the date and before what a code needs; each message fits the check column (about
    18 Hangul or 31 Latin characters, 2026-12-04)."""
    with language(lang):
        ctx = builds.alone(inputs.build)
        formula = str(ctx[Sheet.INPUT][f"{Check.MESSAGE}{inputs.FIRST - 1}"].value)
        words = {col: INPUT[key] for col, key in NOT_HERE.items()}
        after, before = INPUT["need_date"], INPUT["bare_code_end"]
    for col, word in words.items():
        at = formula.index(f'"{word}"')
        assert formula.index(after) < at < formula.index(before)
        branch = formula[formula.rindex("IF(", 0, at) : at]
        assert f'({inputs.box(col)}<>"")' in branch
        assert kinds_in(branch) == ALL - NEEDED[col] - OPTIONAL[col]
        width = sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in word)
        assert width <= 36 if lang == "ko" else len(word) <= 31


def shown(text: str) -> int:
    """A text's width in characters, a Hangul syllable counted twice."""
    return sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in text)


def guide_sheet(lang: str, builds: Builds) -> tuple[Worksheet, dict[Kind, str]]:
    """The input sheet of a `lang` build, and each type's line from the word table."""
    with language(lang):
        return builds.alone(inputs.build)[Sheet.INPUT], {
            x: labels.guide_line(x) for x in SHEET_KINDS
        }


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_every_type_has_a_guide_line_that_fits_its_column(lang: str, builds: Builds) -> None:
    """#47's guide column: one line per type, from the word table the app's field help will
    come from, each line whole in the column. Korean takes `WORD_MARGIN`, and its longest
    line showed whole at 51 in Google Sheets; English takes the measured pixels
    (`latin_fits`): its two longest lines ran past the column at 62 (2026-12-05)."""
    ws, lines = guide_sheet(lang, builds)
    width = ws.column_dimensions[Check.GUIDE].width
    if lang == "en":
        assert [x for x, line in lines.items() if not latin_fits(line, width)] == []
    with language(lang):
        table = {x: labels.field_help(x) for x in SHEET_KINDS}
    assert all(table.values())
    assert all(" · ".join(f"{name}: {words}" for name, words in table[x]) == lines[x]
               for x in SHEET_KINDS)  # fmt: skip
    assert [x for x, line in lines.items() if shown(line) + WORD_MARGIN > width] == []


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_a_buys_amount_is_the_total_before_fees_and_tax_like_a_sells(lang: str) -> None:
    """#285: the fee column takes fees and tax for a buy as for a sale, so the amount's help
    and its heading say both, as the app's form does. The heading keeps its three lines,
    since the heading row is 56 high; that each stays whole beside the filter button is
    `test_input_filter`'s."""
    with language(lang):
        # A buy's and a sale's help: (quantity, words), (amount, words).
        buy, sell = (labels.field_help(x)[-1][1] for x in (Kind.BUY, Kind.SELL))
        heading = labels.INPUT_TRADE_HEADS[column_index_from_string(In.AMOUNT) - 1]
    words = {"ko": "수수료·세금 빼기 전 총액", "en": "total before fees and tax"}
    assert buy == sell == words[lang]
    rows = heading.split("\n")
    assert "tax" in rows[2] if lang == "en" else "세금" in rows[2]


#: The Currency and Amount headings with the hint that a merger, a spin-off and a demerger
#: use them otherwise (#303, decided 2026-12-11); the guide column says how.
HINTED = {
    "ko": ("통화\n(돈의 통화;\n합병 등: 옛 종목)",
           "금액\n(매매: 수수료·\n세금 전; 합병 등:\n주식 수·비율)"),
    "en": ("Currency\n(of the money;\nmergers etc.:\nold stock)",
           "Amount\n(buy, sell: before\nfees and tax;\nmergers etc.:\nshares, ratio)"),
}  # fmt: skip


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_currency_and_amount_headings_hint_at_the_corporate_actions(
    lang: str, builds: Builds
) -> None:
    """#303: the trade columns fill a window about 1280 pixels wide, so the hint is in the
    headings, in view without scrolling; never "분할", the stock split's own type. A heading
    takes four lines at most, English Amount five, and the row is as tall as that: 71 in
    Korean, 75 in English (15 a line); English Currency's width is `test_offering_corporate`'s."""
    with language(lang):
        ws = builds.read(lang)[labels.sheet_name(Sheet.INPUT)]
    row = inputs.FIRST - 1
    shown = (ws[f"{In.CUR}{row}"].value, ws[f"{In.AMOUNT}{row}"].value)
    assert shown == HINTED[lang]
    assert "분할" not in "".join(map(str, shown))
    assert ws.row_dimensions[row].height == {"ko": 71, "en": 75}[lang]
    # Seen in Google Sheets on 2026-12-11: at 24 "(buy, sell: before" broke beside the
    # button, and English Amount took six lines.
    assert ws.column_dimensions[In.AMOUNT].width == {"ko": 20, "en": 25}[lang]


#: The automatic columns after the note column (#303, decided 2026-12-10): the check
#: message, then the guide, one scroll from the trades; the rest to their right; the hidden
#: code last. Each with its width, Korean then English, in the won's builds.
AFTER_NOTE = {
    "M": (("확인", "Check"), (36, 36)),
    "N": (("입력 안내", "What to type"), (51, 69)),
    "O": (("종목명", "Name"), (18, 18)),
    "P": (("단가\n(자동)", "Price per unit\n(automatic)"), (12, 13)),
    "Q": (("정산금액\n(원)", "Settled\n(KRW)"), (13, 13)),
    "R": (("실현손익\n(원)", "Realized gain\n(KRW)"), (12, 12)),
    "S": (("확인 코드", "Check code"), (12, 12)),
}  # fmt: skip


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_check_message_and_the_guide_follow_the_note_column(lang: str, builds: Builds) -> None:
    """#303: M the check message and N the guide, right after the note (L); the name, the
    price per unit, the settled amount and the realized gain after them; S the hidden code.
    The app reads the message and its code by name, and the names point at M and S."""
    i = 0 if lang == "ko" else 1
    wb = builds.read(lang)
    with language(lang):
        ws = wb[labels.sheet_name(Sheet.INPUT)]
    row = inputs.FIRST - 1
    shown = {}
    for col in AFTER_NOTE:
        value = str(ws[f"{col}{row}"].value)
        head = value.removeprefix('=VSTACK("').split('",', 1)[0].replace('"&CHAR(10)&"', "\n")
        shown[col] = (head, ws.column_dimensions[col].width)
    assert shown == {col: (heads[i], widths[i]) for col, (heads, widths) in AFTER_NOTE.items()}
    assert ws[f"M{row}"].value.count("ARRAYFORMULA(LET(kc,") == 1  # the message's formula
    assert ws.column_dimensions["S"].hidden
    assert not ws.column_dimensions["N"].hidden
    # The note over the automatic columns starts them, over the check message; beside it the
    # cell that names a blocked column (#398), the only other one on that row.
    assert [c for c in "MNOPQRS" if ws[f"{c}3"].value] == ["M", "N"]
    assert ws["M3"].value == (
        "자동 확인 · 입력·붙여넣기 금지" if lang == "ko" else "Auto · do not type or paste"
    )
    last = layout.TRADE_LAST_ROW
    refs = {name: wb.defined_names[name].attr_text.split("!")[1]
            for name in ("owl_trade_checks", "owl_trade_check_levels")}  # fmt: skip
    assert refs == {"owl_trade_checks": f"$M${inputs.FIRST}:$M${last}",
                    "owl_trade_check_levels": f"$S${inputs.FIRST}:$S${last}"}  # fmt: skip


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_guide_column_shows_the_line_of_the_rows_type_in_grey(
    lang: str, builds: Builds
) -> None:
    """Right after the check message (N, #303): empty until a type is chosen, then that type's
    line; a word not on the list shows nothing."""
    ws, lines = guide_sheet(lang, builds)
    with language(lang):
        heading = labels.INPUT_TRADE_HEADS[column_index_from_string(Check.GUIDE) - 1]
    formula = str(ws[f"{Check.GUIDE}{inputs.FIRST - 1}"].value)
    assert formula.startswith(f'=VSTACK("{heading}",ARRAYFORMULA(')
    for x, line in lines.items():
        assert f'"{x.value}","{line}"' in formula or f'kc="{x.value}","{line}"' in formula
    assert ws[f"{Check.GUIDE}{inputs.FIRST}"].font.color.rgb[-6:] == style.MUTED
