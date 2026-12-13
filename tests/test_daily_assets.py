"""The hidden daily-assets sheet (#50): total assets on each day of the history.

Google Sheets is not run here: these read the formulas as text.
"""

from __future__ import annotations

import pytest
from openpyxl import Workbook
from openpyxl.worksheet.worksheet import Worksheet

from owlfolio.sheet import layout
from owlfolio.sheet.labels import Sheet, sheet_name
from owlfolio.sheet.layout import Cur, Hold, Tx
from shared_builds import Builds

FIRST = layout.DAILY_ASSETS.first_row


@pytest.fixture(scope="module")
def book(builds: Builds) -> Workbook:
    return builds.read("ko")


@pytest.fixture(scope="module")
def daily(book: Workbook) -> Worksheet:
    ws = book[sheet_name(Sheet.DAILY_ASSETS)]
    assert isinstance(ws, Worksheet)
    return ws


def _formula(ws: Worksheet, cell: str) -> str:
    value = ws[cell].value
    return str(getattr(value, "text", value))


def test_the_days_are_counted_on_the_calendar_to_today(daily: Worksheet) -> None:
    """Not taken from the rates or the closes, which can end days before today."""
    start = layout.HISTORY_START.ref()
    assert daily["A3"].value == f"=IF(N({start})=0,0,MAX(TODAY()-INT({start})+1,0))"
    assert _formula(daily, "A5") == f'=ARRAYFORMULA(IF($A$3=0,"",SEQUENCE($A$3,1,INT({start}))))'


def test_todays_row_is_valued_as_the_past_days_are(daily: Worksheet) -> None:
    """Decided 2026-12-13: the cards' total on the last row alone made its return wrong."""
    for col in "BCDE":
        formula = _formula(daily, f"{col}5")
        for cards in (layout.TOTAL.ref(), layout.NET_IN.ref(), layout.holdings(Hold.VALUE_KRW)):
            assert cards not in formula
        assert "=TODAY()" not in formula
        assert "MAX(t)" not in formula


def test_todays_row_takes_the_quote_and_the_rate_of_now_when_there_is_one(
    daily: Worksheet,
) -> None:
    """The last of the days is today. Only a code with a past close takes its quote."""
    code = _formula(daily, f"{layout.daily_code_cols(1)[0]}5")
    assert f"n,IFERROR(N(INDEX({layout.holdings(Hold.LIVE)},i)),0)," in code
    assert 'v,IF((t=MAX(t))*(n>0)*(x<>"")>0,n,x),' in code
    rate = _formula(daily, f"{layout.daily_currency_cols(1)[0]}5")
    row = layout.CURRENCY_FIRST_ROW + 1
    live, via = (f"'통화 계산'!${c}${row}" for c in (layout.CURRENCY_LIVE, Cur.VIA_USD))
    assert f"IF(t=MAX(t),IF(N({live})>0,{live},IF(N({via})>0,{via},x)),x)" in rate


def test_the_total_sums_the_cash_and_the_codes_and_not_the_rates(daily: Worksheet) -> None:
    assert layout.daily_currency_cols(11) == ("Q", "AC")  # so the cash starts at R
    block = f"$HU$5:$HU${layout.DAILY_ASSETS.last_row},MAX($A$3,1))"
    assert f"LET(v,$R$5:INDEX({block}" in _formula(daily, "B5")
    assert f"LET(v,$AD$5:INDEX({block}" in _formula(daily, "D5")  # the codes'


def test_a_currency_takes_its_days_rate_and_its_cash_only_when_tracked(daily: Worksheet) -> None:
    for slot in range(1, layout.CURRENCY_SLOTS):
        rate, cash = layout.daily_currency_cols(slot)
        assert f'{layout.TRACK_CASH.ref()}<>"yes"),""' in _formula(daily, f"{cash}5")
        day, past = layout.past_rate_cols(slot)
        row = layout.CURRENCY_FIRST_ROW + slot
        table = f"'지난 환율'!${day}$5:${past}${layout.PAST_RATES.last_row}"
        formula = _formula(daily, f"{rate}5")
        assert f"IFERROR(VLOOKUP(t,{table},2,TRUE),'통화 계산'!${Cur.RATE}${row})" in formula
        assert daily[f"{rate}3"].value == f"='통화 계산'!${Cur.CODE}${row}&\"\""


def test_every_code_with_closes_reads_its_own(daily: Worksheet) -> None:
    for slot in range(1, layout.CLOSE_SLOTS + 1):
        quoted, _ = layout.daily_code_cols(slot)
        day, close = layout.past_close_cols(slot)
        assert daily[f"{quoted}3"].value == f"='지난 시세'!$A${FIRST + slot - 1}&\"\""
        formula = _formula(daily, f"{quoted}5")
        assert f"LET(c,${quoted}$3," in formula
        table = f"'지난 시세'!${day}$5:${close}${layout.PAST_CLOSES.last_row}"
        assert f'IFERROR(VLOOKUP(t,{table},2,TRUE),"")' in formula
    assert layout.daily_code_cols(layout.CLOSE_SLOTS)[1] == layout.DAILY_ASSETS.last_col


def test_the_codes_past_the_hundred_count_without_a_close(daily: Worksheet) -> None:
    formula = _formula(daily, "E5")
    listed = f"'지난 시세'!$A$105:$A${layout.PAST_CLOSES.last_row}"
    assert f'REDUCE(t*0,FILTER({listed},{listed}<>""),' in formula
    assert "VLOOKUP" not in formula


def test_a_corporate_actions_old_code_loses_its_shares_and_cost(daily: Worksheet) -> None:
    """And a blank or a text among them is 0: MMULT would refuse the whole history."""
    formula = _formula(daily, f"{layout.daily_code_cols(1)[0]}5")
    for own, old in ((Tx.QTY_CHANGE, Tx.CHANGE2), (Tx.COST_KRW_CHANGE, Tx.COST2_KRW_CHANGE)):
        pair = [f"IFERROR(FILTER({layout.trades(what)},{layout.trades(code)}=c),0)"
                for what, code in ((own, Tx.CODE), (old, Tx.CODE2))]  # fmt: skip
        assert f"LET(x,VSTACK({','.join(pair)}),IF(ISNUMBER(x),x,0))" in formula


def test_a_daily_return_has_money_in_at_the_start_and_out_at_the_end(daily: Worksheet) -> None:
    """Decided 2026-12-13: each on its own, not netted, and by one formula for every day."""
    put_in, taken_out, earned, *_ = layout.DAILY_RETURN_COLS
    flow, day = layout.trades(Tx.FLOW_OWN), layout.trades(Tx.FLOW_DAY)
    last = layout.DAILY_ASSETS.last_row
    for col, side in ((put_in, "<0"), (taken_out, ">0")):
        for slot in range(layout.CURRENCY_SLOTS):  # each currency's at the day's rate
            rate = layout.daily_currency_cols(slot)[0]
            of = f'{layout.trades(Tx.CUR)},${rate}$3,{day},">="&x,{day},"<"&(x+1),{flow},"{side}"'
            assert (
                f"MAP(t,LAMBDA(x,SUMIFS({flow},{of})))*${rate}$5:INDEX(${rate}$5:${rate}${last},"
            ) in _formula(daily, f"{col}5")
    assert _formula(daily, f"{put_in}5").count("-(IF(") == 1  # money in is below 0 there

    def days(col: str) -> str:
        return f"${col}$5:INDEX(${col}$5:${col}${last},MAX($A$3,1))"

    before = f"$B$4:INDEX($B$4:$B${last - 1},MAX($A$3,1))"  # the heading over the first day
    start, first = layout.HISTORY_START.ref(), layout.FIRST_DAY.ref()
    assert (
        f"LET(b,{before},p,IF(ISNUMBER(b),b,0),d,p+{days(put_in)},e,{days('B')},"
        # Nothing to earn on, or a start or an end below 0.
        f"IF((d<0.001)+(p<-0.001)+(e<-0.001)+(t=MIN(t))*(INT({start})>INT({first}))>0,0,"
        f"(e+{days(taken_out)})/d-1))"
    ) in _formula(daily, f"{earned}5")


def test_the_index_starts_from_one_and_the_drawdown_from_its_peak(daily: Worksheet) -> None:
    *_, earned, index, peak, down = layout.DAILY_RETURN_COLS
    assert f"SCAN(1,${earned}$5:" in _formula(daily, f"{index}5")
    assert "LAMBDA(j,x,j*(1+x))" in _formula(daily, f"{index}5")
    assert f"SCAN(1,${index}$5:" in _formula(daily, f"{peak}5")
    assert f"/${peak}$5:" in _formula(daily, f"{down}5")
    # Beside the codes, not among the columns the total sums.
    assert earned not in _formula(daily, "B5")


def test_the_sheet_is_hidden_and_has_the_rows_the_history_fills(daily: Worksheet) -> None:
    assert daily.sheet_state == "hidden"
    assert layout.DAILY_ASSETS.rows >= 5 * 365 + 2 + 1
    assert daily.max_row == layout.DAILY_ASSETS.last_row + 1


def test_every_day_of_the_history_sheets_shows_as_a_date(book: Workbook) -> None:
    """The column has the format, not only the cell whose formula fills it."""
    days = [(Sheet.DAILY_ASSETS, "A"), (Sheet.PAST_CLOSES, "B")]
    days += [(Sheet.PAST_RATES, layout.past_rate_cols(s)[0]) for s in range(1, 12)]
    days += [(Sheet.PAST_CLOSES, layout.past_close_cols(s)[0]) for s in range(1, 101)]
    for on, col in days:
        assert book[sheet_name(on)].column_dimensions[col].number_format == "yyyy-mm-dd", col
