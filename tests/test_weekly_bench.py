"""#495: the chosen benchmark beside the portfolio on the weeks of `owl_weekly`.

Read as formula text from the built workbook: no spreadsheet is calculated here, so the
values are looked at in Google Sheets.
"""

from __future__ import annotations

import pytest
from openpyxl.worksheet.worksheet import Worksheet

from owlfolio.sheet import labels, labels_en, layout
from owlfolio.sheet.labels import Sheet, language
from owlfolio.sheet.sheets import contract
from shared_builds import Builds

LANGS = ["ko", "en"]
FIRST = layout.WEEKLY_BENCHMARK.first_row


def bench(lang: str, builds: Builds) -> Worksheet:
    names = labels_en.SHEET_NAMES if lang == "en" else labels.SHEET_NAMES
    return builds.read(lang, sample=True)[names[Sheet.WEEKLY_BENCH]]


def text(ws: Worksheet, cell: str) -> str:
    value = ws[cell].value
    return str(getattr(value, "text", value))


def test_the_two_names_are_read_and_the_version_is_unchanged() -> None:
    entries = {e.name: e for e in contract.ENTRIES}
    assert (entries["owl_weekly_benchmark"].app, entries["owl_weekly_benchmark"].shape) == (
        "read",
        (262, 3),
    )
    assert entries["owl_benchmark_change_5y"].shape == (1, 1)
    # The older name keeps its cell and its period: adding names does not raise the version.
    assert entries["owl_benchmark_change"].source == layout.BENCH_CHANGE
    assert contract.CONTRACT_VERSION == 8


@pytest.mark.parametrize("lang", LANGS)
def test_the_rows_are_the_weeks_of_the_weekly_assets(lang: str, builds: Builds) -> None:
    ws = bench(lang, builds)
    assert ws.sheet_state == "hidden"
    with language(lang):
        index, days = layout.history(layout.DAILY_RETURN_COLS[3]), layout.history("A")
    # The same days of the daily sheet, by the weekly assets' mask.
    mask = f"(WEEKDAY(d,2)={layout.WEEK_END_DAY})+(d=MAX(d))>0"
    assert f"LET(d,{days},FILTER(d,{mask})))" in text(ws, f"A{FIRST}")
    assert f"LET(d,{days},ARRAYFORMULA(FILTER({index},{mask})-1)))" in text(ws, f"D{FIRST}")
    # Nothing under the first cell of a column, so each spills whole.
    below = [
        ws.cell(r, c).value for r in range(FIRST + 1, FIRST + layout.WEEKS) for c in range(1, 5)
    ]
    assert below == [None] * len(below)


@pytest.mark.parametrize("lang", LANGS)
def test_both_returns_start_on_the_historys_first_day(lang: str, builds: Builds) -> None:
    ws = bench(lang, builds)
    first_day = f"${layout.FIRST_DAY.col}${layout.FIRST_DAY.row}"  # the card's own sheet
    with language(lang):
        start = layout.HISTORY_START.ref()
        daily_index = layout.history(layout.DAILY_RETURN_COLS[3])
        twr_days = layout.DAILY_COUNT.ref()
        lists = builds.read(lang, sample=True)[labels.sheet_name(Sheet.LISTS)]
    # The two histories are asked from that day; the older card's change stays since the first
    # trade day, and `owl_twr` is the same daily index's last value.
    for col in "FH":
        assert f"LET(s,{start}," in text(ws, f"{col}{FIRST}")
    assert first_day in text(lists, layout.BENCH_CHANGE.a1)
    assert start not in text(lists, layout.BENCH_CHANGE.a1)
    assert text(lists, layout.TWR.a1) == f'=IF({twr_days}=0,"",INDEX({daily_index},{twr_days})-1)'
    # Today's row and the named cell work from the same four cells, so they agree.
    change = text(ws, layout.BENCH_CHANGE_5Y.a1)
    assert change.startswith('=IF(OR($B$3="",$E$3=""),"",$E$3/$B$3*')
    assert "IF(x=TODAY(),$E$3," in text(ws, f"B{FIRST}")
    assert "IF(x=TODAY(),$D$3," in text(ws, f"C{FIRST}")


def test_without_closes_the_benchmark_columns_are_empty(builds: Builds) -> None:
    ws = bench("ko", builds)
    # No first close (no trade, or a ticker Google does not answer): "" and no error. The
    # history itself is "" when Google gives none (`past_rates.history`).
    assert text(ws, f"B{FIRST}").startswith('=ARRAYFORMULA(IF($B$3="","",')
    assert text(ws, f"C{FIRST}").startswith('=ARRAYFORMULA(IF($B$3="","",')
    # A week before the first close (a start on a weekend) takes the start's, not an empty cell.
    assert "IFERROR(VLOOKUP(x,h,2,TRUE),$B$3)" in text(ws, f"B{FIRST}")
    assert "IFERROR(VLOOKUP(x,h,2,TRUE),$C$3)" in text(ws, f"C{FIRST}")


def test_the_sheet_asks_google_for_two_histories_and_the_two_values_of_now(
    builds: Builds,
) -> None:
    ws = bench("ko", builds)
    calls = [
        str(getattr(c.value, "text", c.value)).count("GOOGLEFINANCE(")
        for row in ws.iter_rows()
        for c in row
    ]
    assert sum(calls) == 4  # the index's closes and price, the currency's rates and rate
