"""The currency calculation sheet ("통화 계산") equals the old builder's, blank and sample."""

from __future__ import annotations

from pathlib import Path

import pytest

from old_build import KINDS, built_digest, stored_digest
from owlfolio.sheet import labels_en, layout
from owlfolio.sheet.context import new_build
from owlfolio.sheet.labels import (
    CURRENCY_CALC_HEADS,
    CURRENCY_VIEW,
    DASHBOARD,
    GUIDE_STUCK_ROWS,
    SHORT,
    Sheet,
    sheet_name,
)
from owlfolio.sheet.layout import Cur, Tx
from owlfolio.sheet.refs import down, sheet
from owlfolio.sheet.sheets import currencies, currency_view, dashboard, inputs, settings


@pytest.mark.parametrize("kind", KINDS)
def test_currency_sheet_equals_the_old_build(kind: str, tmp_path: Path) -> None:
    built = built_digest(currencies.build, Sheet.CURRENCIES, kind, tmp_path)
    assert built == stored_digest(Sheet.CURRENCIES, kind)


R = layout.CURRENCY_FIRST_ROW + 1


def _cell(col: str) -> str:
    ctx = new_build(sample=False)
    currencies.build(ctx)
    return str(ctx[Sheet.CURRENCIES][f"{col}{R}"].value)


def test_todays_rate_falls_back_from_google_to_the_dollar_to_the_last_exchange() -> None:
    """#47: Google's pair, the pair through the dollar, the app's saved rate, then the
    latest exchange's own rate; 0 when there is none (the dashboard warns of it)."""
    rate = _cell(Cur.RATE)
    order = [f"ISNUMBER(${layout.CURRENCY_LIVE}{R})", f"ISNUMBER(${Cur.VIA_USD}{R})",
             f"ISNUMBER(${Cur.SAVED}{R})", f"ISNUMBER(${Cur.TRADE_RATE}{R})"]  # fmt: skip
    assert [rate.index(x) for x in order] == sorted(rate.index(x) for x in order)
    assert rate.endswith(f"${Cur.TRADE_RATE}{R},0))))))")
    assert '"CURRENCY:"&$A6&"USD")*GOOGLEFINANCE("CURRENCY:"&"USD"&' in _cell(Cur.VIA_USD)


def test_the_last_exchange_rate_is_its_amount_over_its_quantity_not_the_rate_column() -> None:
    """The trade calculation's rate column reads today's rate: reading it here would make
    today's rate read itself. The latest is the largest cash order key: the later date,
    then the one counted last on that date (#47 piece 11a)."""
    own = _cell(Cur.TRADE_RATE)
    assert layout.trades(Tx.RATE) not in own
    for col in (Tx.ORDER, Tx.AMOUNT, Tx.QTY):
        assert layout.trades(col) in own
    amount = layout.trades(Tx.AMOUNT)  # an exchange with no amount would give a rate of 0
    assert f'"fx_buy",{amount},">0"),MAXIFS(' in own
    assert f'"fx_sell",{amount},">0")),IF(o=0,"",' in own


def test_the_exchange_date_shows_only_when_its_rate_is_used() -> None:
    day = _cell(Cur.TRADE_DAY)
    assert day.startswith(f'=IF(OR($A{R}="",')
    assert f"ISNUMBER(${Cur.VIA_USD}{R}),AND(" in day
    assert f'NOT(ISNUMBER(${Cur.TRADE_RATE}{R}))),"",' in day
    assert layout.trades(Tx.DAY) in day


def test_the_dashboard_and_the_currency_view_name_the_exchange_used() -> None:
    """#47: "GBP 환율을 못 가져와 2023-05-02 환전의 환율로 계산합니다."; the currency
    view's three-month chart, which Google cannot draw for it, shows the date instead."""
    ctx = new_build(sample=False)
    dashboard.build(ctx)
    currency_view.build(ctx)
    warning = "&".join(dashboard.warning_kinds())  # every kind of warning (#300)
    assert f'"{DASHBOARD["trade_rate_mid"]}"&TEXT(' in warning
    assert f'"yyyy-mm-dd")&"{DASHBOARD["trade_rate_end"]}",' in warning
    chart = str(ctx[Sheet.CURRENCY_VIEW][f"F{layout.CV_TREND_FIRST}"].value)  # #47 7c: F:N
    assert chart.endswith(f'"yyyy-mm-dd")&"{CURRENCY_VIEW["trade_rate"]}"))')


def test_no_rate_is_typed_on_the_input_sheet() -> None:
    """#47: the manual-rate cells are gone. Today's rate reads nothing on the input sheet,
    the settings stop after the saved-rates switch below the new money, and no message sends
    the person there."""
    ctx = new_build(sample=False)
    currencies.build(ctx)
    inputs.build(ctx)
    settings.build(ctx)  # ③, whose last row is the new money (#47)
    entry = sheet(sheet_name(Sheet.INPUT))
    for col in (Cur.RATE, Cur.TRADE_DAY):
        assert entry not in _cell(col)
    ws, label = ctx[Sheet.SETTINGS], layout.SETTINGS_LABEL_COL
    below = range(layout.SAVE_RATES.row + 1, layout.RISK_FREE.row)  # #182, #496: nothing between
    assert [ws[f"{c}{r}"].value for r in below for c in (label, layout.CONTRIBUTION.col)] == [
        None
    ] * (2 * len(below))
    for table, rows in ((DASHBOARD.korean, GUIDE_STUCK_ROWS.korean),
                        (labels_en.DASHBOARD, labels_en.GUIDE_STUCK_ROWS)):  # fmt: skip
        assert "③" not in table["no_rate"]
        # #366: it names, between single quotes, the guide row that says what to do;
        # renaming that row, or the name in the sentence, breaks this.
        quoted = table["no_rate"].split("'")
        assert len(quoted) == 3
        assert quoted[1] in [title for title, _ in rows]
    for rows in (GUIDE_STUCK_ROWS.korean, labels_en.GUIDE_STUCK_ROWS):
        assert [fix for _, fix in rows if "수동 환율" in fix or "manual rate" in fix] == []


def test_each_currency_row_has_an_empty_date_cell_for_its_saved_rate() -> None:
    """#130: the day the app saved the rate, five columns right of it, a date, empty."""
    ctx = new_build(sample=False)
    currencies.build(ctx)
    ws, area = ctx[Sheet.CURRENCIES], layout.CURRENCY_SAVED_DAYS
    assert (area.first_col, area.last_col) == (Cur.SAVED_DAY, Cur.SAVED_DAY) == ("AC", "AC")
    assert (area.first_row, area.last_row) == (layout.CURRENCY_FIRST_ROW, layout.CURRENCY_LAST_ROW)
    cells = [ws[f"{Cur.SAVED_DAY}{r}"] for r in range(area.first_row, area.last_row + 1)]
    assert [c.value for c in cells] == [None] * layout.CURRENCY_SLOTS
    assert {c.number_format for c in cells} == {"yyyy-mm-dd"}
    assert ws[f"{Cur.SAVED_DAY}4"].value == CURRENCY_CALC_HEADS["AC"]


def test_the_saved_rate_is_named_only_when_it_is_the_rate_used() -> None:
    """#130: neither Google's pair nor the one through the dollar, and the saved code is
    the row's. A day that is not a number above 0 (text, empty, 0) is an unknown day."""
    known, unknown = _cell(Cur.SAVED_USED_DAY), _cell(Cur.SAVED_USED_UNKNOWN)
    live, via = f"ISNUMBER(${layout.CURRENCY_LIVE}{R})", f"ISNUMBER(${Cur.VIA_USD}{R})"
    for formula in (known, unknown):
        assert f"NOT({live})" in formula
        assert f"NOT({via})" in formula
        assert f"${Cur.SAVED_CODE}{R}=$A{R}" in formula
        assert f"ISNUMBER(${Cur.SAVED}{R})" in formula
        assert f"$A{R}<>{layout.BASE.ref()}" in formula  # the base needs no saved rate
        assert f"ISNUMBER(${Cur.SAVED_DAY}{R})" in formula
        assert f"N(${Cur.SAVED_DAY}{R})>0" in formula
    assert known.endswith(f'${Cur.SAVED_DAY}{R},"")')
    assert unknown.endswith(',1,"")')


def test_the_dashboard_names_the_currency_and_the_day_of_a_saved_rate() -> None:
    """#130: "GBP 환율을 못 가져와 2026-12-01 에 저장한 환율로 계산합니다.  ", and "(날짜 모름)"
    with no day; each line ends with two spaces like the others."""
    ctx = new_build(sample=False)
    dashboard.build(ctx)
    warning = "&".join(dashboard.warning_kinds())  # every kind of warning (#300)
    cur = sheet(sheet_name(Sheet.CURRENCIES))
    for table in (DASHBOARD.korean, labels_en.DASHBOARD):
        assert table["saved_rate_end"].endswith("  ")
        assert table["saved_rate_unknown"].endswith("  ")
    for key in ("saved_rate_mid", "saved_rate_end", "saved_rate_unknown"):
        assert DASHBOARD[key] in warning
    assert f"{cur}${Cur.SAVED_USED_DAY}$" in warning
    assert f"{cur}${Cur.SAVED_USED_UNKNOWN}$" in warning
    # It follows the exchange's line and comes before the saved prices' line.
    traded, named = (
        warning.index(f"{cur}${Cur.TRADE_DAY}$"),
        warning.index(f"{cur}${Cur.SAVED_USED_DAY}$"),
    )
    assert traded < named < warning.index(DASHBOARD["saved"])


def test_the_currencies_past_the_twelfth_slot_are_named_on_both_sheets() -> None:
    """#259: the currency list runs on past the twelve rate slots, and a currency there has
    no rate, so it counts as 0. The currency sheet (A3) and the dashboard's warning name the
    codes from the thirteenth row on, and say nothing while that part of the list is empty."""
    ctx = new_build(sample=False)
    currencies.build(ctx)
    dashboard.build(ctx)
    first = layout.CURRENCY_LAST_ROW + 1
    cur = sheet(sheet_name(Sheet.CURRENCIES))
    own = str(ctx[Sheet.CURRENCIES][layout.UNCOUNTED_CURRENCIES.a1].value)
    warning = "&".join(dashboard.warning_kinds())  # every kind of warning (#300)
    assert layout.UNCOUNTED_CURRENCIES.on is Sheet.CURRENCIES
    assert own.startswith("=IFERROR(")  # no code past the slots: FILTER finds none, ""
    codes = down(Cur.CODE, first)
    assert f'"{DASHBOARD["uncounted"]}"&TEXTJOIN(", ",TRUE,FILTER({codes},{codes}<>""))' in own
    assert f'&"{DASHBOARD["uncounted_end"]}","")' in own
    # The dashboard's line names three, then how many more (#365, decided 2026-12-11).
    codes = down(Cur.CODE, first, cur)
    assert (
        f'IFERROR(LET(c,FILTER({codes},{codes}<>""),n,ROWS(c),"{DASHBOARD["uncounted"]}"'
        f'&TEXTJOIN(", ",TRUE,CHOOSEROWS(c,SEQUENCE(MIN(3,n))))'
        f'&IF(n>3,"{SHORT["more"]}"&(n-3)&"{SHORT["more_end"]}","")'
        f'&"{DASHBOARD["uncounted_end"]}"),"")'
    ) in warning
    # Money left out of the total comes first: right after the rows with a wrong quantity.
    assert warning.index(DASHBOARD["uncounted"]) < warning.index(DASHBOARD["no_price"])
    for table in (DASHBOARD.korean, labels_en.DASHBOARD):
        assert str(layout.CURRENCY_SLOTS) in table["uncounted"]
        assert table["uncounted_end"].endswith("  ")


def test_the_app_still_reads_twelve_currency_rows() -> None:
    """#259 (decided 2026-12-10): the slots stay at twelve and `owl_currencies` with them; a
    thirteenth currency has no row the app sees."""
    area = layout.CURRENCY_READ
    assert (area.first_row, area.last_row) == (layout.CURRENCY_FIRST_ROW, layout.CURRENCY_LAST_ROW)
    assert layout.CURRENCY_SLOTS == area.last_row - area.first_row + 1 == 12


def test_the_rank_puts_the_base_first_then_the_foreign_currencies_by_value() -> None:
    """#258 (decided 2026-12-10): 1 for the base whatever its value; then each foreign
    currency after every foreign one worth more, and after those worth the same listed above
    it, so equal values keep the trades' order. Rows stay where they are: only the views
    read through the rank. The column is outside `owl_currencies` (A:H)."""
    ctx = new_build(sample=False)
    currencies.build(ctx)
    ws = ctx[Sheet.CURRENCIES]
    code, krw = (down(c, layout.CURRENCY_FIRST_ROW) for c in (Cur.CODE, Cur.KRW))
    base = layout.BASE.ref()
    foreign = f'({code}<>{base})*({code}<>"")'
    above = f"SUMPRODUCT({foreign}*(({krw}>x)+({krw}=x)*(ROW({code})<r)))"
    expected = (f"=ARRAYFORMULA(MAP({code},{krw},ROW({code}),LAMBDA(k,x,r,IF(k=\"\",,"
                f"IF(k={base},1,2+{above})))))")  # fmt: skip
    assert ws[f"{Cur.RANK}{layout.CURRENCY_FIRST_ROW}"].value == expected
    assert ws[f"{Cur.RANK}4"].value == CURRENCY_CALC_HEADS["AF"]
    assert (layout.CURRENCY_READ.last_col, Cur.RANK) == ("H", "AF")  # after AE, the last one
