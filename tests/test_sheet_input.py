"""The input sheet ("입력"): its stored digest, and no demand for date order.

The digest covers its values, formulas, data validations and conditional
formats; the sample build adds the example trades, names, targets and settings.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from old_build import KINDS, built_digest, stored_digest
from owlfolio.sheet import layout, style
from owlfolio.sheet.context import Build, new_build
from owlfolio.sheet.labels import INPUT, Sheet
from owlfolio.sheet.layout import Check, Found, In, Set, Tx
from owlfolio.sheet.sheets import inputs, settings
from shared_builds import Builds


def _input_sheet(ctx: Build) -> None:
    """The input sheet and the settings sheet, where ② and ③ moved (#47)."""
    inputs.build(ctx)
    settings.build(ctx)


@pytest.mark.parametrize("kind", KINDS)
def test_input_sheet_equals_its_stored_digest(kind: str, tmp_path: Path) -> None:
    built = built_digest(_input_sheet, Sheet.INPUT, kind, tmp_path)
    assert built == stored_digest(Sheet.INPUT, kind)


def test_the_order_and_id_columns_are_hidden_empty_and_apart(builds: Builds) -> None:
    """#47: B (order, #72) and D (ID, #70) sit between visible columns, so a sort carries
    them, and stay empty until their tickets fill them."""
    ws = builds.read("ko", sample=True)["입력"]
    assert [c for c in "ABCDE" if ws.column_dimensions[c].hidden] == list(In.HIDDEN)
    rows = range(inputs.FIRST, layout.TRADE_LAST_ROW + 1)
    assert [f"{c}{r}" for c in In.HIDDEN for r in rows if ws[f"{c}{r}"].value is not None] == []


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


def test_the_price_per_unit_is_a_buys_or_sales_gross_over_its_quantity() -> None:
    """#47: once a buy's amount is its total, a price per share typed there shows here.

    Only Buy and Sell rows get one; every other row's cell stays empty.
    """
    ctx = new_build()
    inputs.build(ctx)
    formula = str(ctx[Sheet.INPUT][f"{Check.UNIT}{inputs.FIRST - 1}"].value)
    kind, gross, qty = (layout.column(Sheet.TRADES, c, inputs.FIRST)
                        for c in (Tx.KIND, Tx.GROSS, Tx.QTY))  # fmt: skip
    assert f'IF((({kind}="buy")+({kind}="sell"))>0,IFERROR({gross}/{qty},""),"")' in formula


def test_an_exchange_row_says_what_its_code_and_currency_must_be() -> None:
    """#47: an exchange's code is the currency bought or sold, never the base, and its
    money is the base; one between two foreign currencies is named as #49's."""
    ctx = new_build()
    inputs.build(ctx)
    formula = str(ctx[Sheet.INPUT][f"{Check.MESSAGE}{inputs.FIRST - 1}"].value)
    for key in ("fx_currency", "fx_base", "fx_between"):
        assert INPUT[key] in formula
    assert "#49" in INPUT["fx_between"]


def test_a_row_at_the_rate_today_is_noted_in_grey_when_nothing_else_is_wrong() -> None:
    """#47: a foreign row valued at the rate today (none of its currency held) is noted,
    not warned of: the message's last branch, read from the calculation's flag, in grey."""
    ctx = new_build()
    inputs.build(ctx)
    ws = ctx[Sheet.INPUT]
    formula = str(ws[f"{Check.MESSAGE}{inputs.FIRST - 1}"].value)
    flag = layout.column(Sheet.TRADES, Tx.AT_TODAY, inputs.FIRST)
    head, tail = formula.split(f'{flag},0),0)=1,"{INPUT["at_today"]}",""')
    assert set(tail) == {")"}  # the last branch: every red message comes first
    assert INPUT["short"] in head
    first = f"{Check.MESSAGE}{inputs.FIRST}"
    rules = [r for cf in ws.conditional_formatting if str(cf.sqref).startswith(first)
             for r in cf.rules]  # fmt: skip
    end = INPUT["converted_end"]  # a buy's shortfall converted, also a note (#47)
    grey = f'OR(${first}="{INPUT["at_today"]}",RIGHT(${first},{len(end)})="{end}")'
    assert [(r.formula, r.dxf.font.color.rgb[-6:]) for r in rules] == [([grey], style.MUTED)]


def test_a_buys_shortfall_is_noted_with_its_amount_after_every_red_message() -> None:
    """#47: "850 USD 오늘 환율로 환전", from the calculation's shortfall and currency,
    rounded to cents before it is shown, as the excess is (#109)."""
    ctx = new_build()
    inputs.build(ctx)
    formula = str(ctx[Sheet.INPUT][f"{Check.MESSAGE}{inputs.FIRST - 1}"].value)
    short = layout.column(Sheet.TRADES, Tx.FX_SHORT, inputs.FIRST)
    assert f"ROW({short}),{short},0),0),2)>0,TEXT(ROUND(" in formula
    assert f'{short},0),0),2)),"#,###","#,##0.00"))&" "&XLOOKUP(' in formula
    end = formula.index(INPUT["converted_end"])
    assert formula.index(INPUT["over_sold"]) < end < formula.index(INPUT["at_today"])


def test_a_withdrawal_or_a_sale_beyond_what_is_held_names_the_excess() -> None:
    """#47: "480 USD more than held was sold", from the calculation's excess and currency,
    on a Withdrawal or Sell currency row only; a buy's shortfall is converted instead."""
    ctx = new_build()
    inputs.build(ctx)
    formula = str(ctx[Sheet.INPUT][f"{Check.MESSAGE}{inputs.FIRST - 1}"].value)
    over = layout.column(Sheet.TRADES, Tx.FX_EXCESS, inputs.FIRST)
    # Rounded to cents first: a remainder of 1e-8 showed 700,000.00 KRW (#109).
    assert 'IF(((kc="withdrawal")+(kc="fx_sell")>0)*(ROUND(IFERROR(XLOOKUP(ROW(' in formula
    assert f"{over},0),0),2)>0)>0," in formula
    assert f'{over},0),0),2)),"#,###","#,##0.00"))' in formula
    for key in ("over_withdrawn", "over_sold"):
        assert INPUT[key] in formula
    assert formula.index(INPUT["over_sold"]) < formula.index(INPUT["at_today"])


def test_the_heading_formula_shows_the_heading_text() -> None:
    ctx = new_build()
    inputs.build(ctx)
    head = str(ctx[Sheet.INPUT][f"{Check.NET_KRW}{inputs.FIRST - 1}"].value)
    assert head.startswith('=VSTACK("정산금액"&CHAR(10)&"(원)",ARRAYFORMULA(')


def test_a_bare_six_digit_code_is_answered_with_the_form_to_write() -> None:
    """#35: typing 005930, the row's check says to write KRX:005930.

    It comes right after the missing date, before every other message, on every row but an
    exchange's, whose code is a currency (#47).
    """
    ctx = new_build()
    inputs.build(ctx)
    formula = str(ctx[Sheet.INPUT][f"{Check.MESSAGE}{inputs.FIRST - 1}"].value)
    c = In.CODE
    code = f"TRIM(${c}$5:INDEX(${c}:${c},ROWS(${c}:${c})))"
    assert (
        '"날짜 필요",IF((1-((kc="fx_buy")+(kc="fx_sell")>0))*'
        f'REGEXMATCH({code}&"","^[0-9]{{6}}$")>0,'
        f'"KRX:"&{code}&" 처럼 적기 (코스닥은 KOSDAQ:)",'
        'IF(((kc="buy")'  # the row's type as its code (#36)
    ) in formula


def test_a_date_earlier_than_the_row_above_is_not_flagged() -> None:
    ctx = new_build(sample=False)
    inputs.build(ctx)
    ws = ctx[Sheet.INPUT]
    above = f"${In.DAY}${inputs.FIRST - 1}:"
    assert above not in ws[f"{Check.MESSAGE}{inputs.FIRST - 1}"].value
    for rng in ws.conditional_formatting:
        assert not str(rng.sqref).startswith(f"{In.DAY}{inputs.FIRST + 1}:"), rng.sqref


#: A range that stops at a fixed row, such as `$D$5:$D$1004` or `'거래 계산'!$X$5:$X$1004`.
CLOSED_RANGE = re.compile(r"\$?[A-Z]{1,3}\$?\d+:\$?[A-Z]{1,3}\$?\d+")


@pytest.mark.parametrize("col", [Check.NAME, Check.NET_KRW, Check.REALIZED_KRW, Check.MESSAGE])
def test_a_trade_below_the_styled_rows_reaches_the_automatic_columns(col: str) -> None:
    """#53: a trade typed in a row added below row 1004 gets its name, amount, gain and check.

    The formulas are read as text (no spreadsheet engine runs here), so what this shows is
    that none of them stops at a fixed row: each range runs to the end of its sheet.
    """
    ctx = new_build()
    inputs.build(ctx)
    formula = str(ctx[Sheet.INPUT][f"{col}{inputs.FIRST - 1}"].value)
    # The type alias table is a fixed table, not trade rows (#36).
    assert CLOSED_RANGE.findall(formula.replace(layout.KIND_ALIASES.ref(), "")) == []
    assert "INDEX(" in formula


def test_the_check_finds_a_short_position_by_the_input_row_not_by_sheet_height() -> None:
    """The calculation sheet may be shorter than the input sheet: its value is looked up by row."""
    ctx = new_build()
    inputs.build(ctx)
    formula = str(ctx[Sheet.INPUT][f"{Check.MESSAGE}{inputs.FIRST - 1}"].value)
    assert "XLOOKUP(ROW(" in formula


def test_the_rows_note_names_the_way_that_keeps_the_look_and_rules_of_the_last_row() -> None:
    """Seen in Google Sheets: inserting a row below row 1004 carries its look and rules."""
    ctx = new_build()
    inputs.build(ctx)
    note = str(ctx[Sheet.INPUT][f"{In.CODE}3"].value)
    assert f"{layout.TRADE_LAST_ROW:,}행" in note
    assert "아래에 행 1개 삽입" in note


def test_the_last_trade_row_holds_one_unseen_value_so_google_keeps_every_styled_row() -> None:
    """Seen in Google Sheets: with no value on the last styled row, the import cut the sheet
    to 1,000 rows and left rows 222-1000 unstyled; a value on row 1004 kept them all (a guess
    at the cause: Google keeps styled empty rows only above a row that holds a value).
    """
    ctx = new_build()
    inputs.build(ctx)
    ws = ctx[Sheet.INPUT]
    last = layout.TRADE_LAST_ROW
    filled = [c for c in ws[last] if c.value is not None]
    assert [c.coordinate for c in filled] == [f"{inputs.ANCHOR}{last}"]
    cell = filled[0]
    assert cell.font.color is not None
    assert cell.font.color.rgb[-6:] == cell.fill.fgColor.rgb[-6:]  # same colour as its ground


def test_nothing_sits_below_the_last_trade_row() -> None:
    """A row added at the bottom takes the look and rules of the row above it, not a note's."""
    ctx = new_build(sample=True)
    inputs.build(ctx)
    ws = ctx[Sheet.INPUT]
    assert ws.max_row == layout.TRADE_LAST_ROW
    below = ws.iter_rows(min_row=layout.TRADE_LAST_ROW + 1)
    assert [c.coordinate for row in below for c in row if c.value is not None] == []


def test_the_choices_and_highlights_still_end_at_the_last_styled_row() -> None:
    """The limit the note names: validations and conditional formats cannot be open-ended."""
    ctx = new_build()
    inputs.build(ctx)
    ws = ctx[Sheet.INPUT]
    last = layout.TRADE_LAST_ROW
    ranges = {str(dv.sqref) for dv in ws.data_validations.dataValidation}
    expected = {f"{In.DAY}5:{In.DAY}{last}", f"{In.KIND}5:{In.KIND}{last}",
                f"{In.CUR}5:{In.CUR}{last}", f"{In.QTY}5:{In.FEE}{last}"}  # fmt: skip
    assert expected <= ranges
