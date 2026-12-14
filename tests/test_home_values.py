"""#493: the small values Home reads that no card holds, named for the app.

Read as formula text from the built workbook: no spreadsheet is calculated here, so the
figures themselves are looked at in Google Sheets. The names and their shapes are in
`app/contract.json` (`tests/test_build_templates.py` keeps it equal to the build).
"""

from __future__ import annotations

import pytest
from openpyxl.worksheet.worksheet import Worksheet

from owlfolio.sheet import labels, labels_en, layout
from owlfolio.sheet.labels import DASHBOARD, Sheet, language
from owlfolio.sheet.layout import Cell, Hold
from owlfolio.sheet.sheets import dashboard
from shared_builds import Builds

LANGS = ["ko", "en"]
hc = layout.holdings


def lists(lang: str, builds: Builds) -> Worksheet:
    names = labels_en.SHEET_NAMES if lang == "en" else labels.SHEET_NAMES
    return builds.read(lang, sample=True)[names[Sheet.LISTS]]


def here(cell: Cell) -> str:
    return f"${cell.col}${cell.row}"


@pytest.mark.parametrize("lang", LANGS)
def test_the_return_rate_is_gain_over_net_deposits_and_empty_without_them(
    lang: str, builds: Builds
) -> None:
    net, total = here(layout.NET_IN), here(layout.TOTAL)
    formula = lists(lang, builds)[layout.RETURN_RATE.a1].value
    assert formula == f'=IF(N({net})<=0,"",({total}-{net})/{net})'


@pytest.mark.parametrize("lang", LANGS)
def test_todays_change_sums_the_holdings_and_its_rate_has_the_cards_denominator(
    lang: str, builds: Builds
) -> None:
    ws = lists(lang, builds)
    change = here(layout.TODAY_CHANGE)
    with language(lang):
        today, stocks = hc(Hold.TODAY_KRW), f"SUM({hc(Hold.VALUE_KRW)})"
    assert ws[layout.TODAY_CHANGE.a1].value == f"=SUM({today})"
    # The dashboard's stock line: the change over the stocks' value less the change.
    assert ws[layout.TODAY_CHANGE_RATE.a1].value == (
        f'=IF({stocks}-{change}=0,"",{change}/({stocks}-{change}))'
    )


@pytest.mark.parametrize("lang", LANGS)
def test_the_class_shares_are_eight_rows_of_two_largest_first_with_cash_a_row(
    lang: str, builds: Builds
) -> None:
    shares = layout.CLASS_SHARES
    assert (shares.rows, shares.cols) == (8, 2)
    with language(lang):
        cash = DASHBOARD["cash"]
    formula = str(lists(lang, builds)[f"{shares.first_col}{shares.first_row}"].value)
    total = here(layout.TOTAL)
    assert f'VSTACK(k,"{cash}")' in formula
    assert f"IF({total}=0,0,a/{total})" in formula
    assert ",2,FALSE)" in formula  # sorted by the share, largest first
    assert formula.count(f",{shares.rows},{shares.cols})") == 1  # no more than 8 rows


@pytest.mark.parametrize("lang", LANGS)
def test_each_part_of_the_gain_is_read_over_the_total_gain_and_empty_when_it_is_0_or_less(
    lang: str, builds: Builds
) -> None:
    """Decided 2026-12-15: over a negative total a part that lost would read as a gain."""
    ws, parts = lists(lang, builds), layout.PARTS_SHARE
    assert (parts.rows, parts.cols) == (layout.PARTS.rows, 1)
    with language(lang):
        gain = layout.MADE.ref()
        amounts = [Cell(Sheet.DASHBOARD, "D", layout.PARTS.first_row + i).ref()
                   for i in range(parts.rows)]  # fmt: skip
    for i, amount in enumerate(amounts):
        formula = ws[f"{parts.first_col}{parts.first_row + i}"].value
        assert formula == f'=IF(N({gain})<=0,"",N({amount})/{gain})'


@pytest.mark.parametrize("lang", LANGS)
def test_there_is_one_short_signal_line_for_each_signal(lang: str, builds: Builds) -> None:
    ws, short = lists(lang, builds), layout.SIGNAL_SHORT
    assert (short.rows, short.cols) == (len(layout.SIGNAL_KEYS), 1)
    with language(lang):
        expected = dashboard.short_signals()
    assert [ws[f"{short.first_col}{short.first_row + i}"].value for i in range(short.rows)] == (
        expected
    )


@pytest.mark.parametrize("lang", LANGS)
def test_a_short_signal_line_is_under_30_characters_at_its_longest(lang: str) -> None:
    """The words plus the longest thing each line puts in: a name cut to 12 and a share
    (6), a count (3), an amount (15, so under a trillion), the base's code (4)."""
    with language(lang):
        w = DASHBOARD
        paths = {
            "focus": [12 + 1 + 6, len(w["short_focus_none"])],
            "targets": [3 + len(w["short_targets_off"]), len(w["short_targets_unset"]),
                        len(w["short_targets_ok"])],
            "cash": [len(w["short_cash_untracked"]), len(w["short_cash_negative"]),
                     len(w["short_cash"]) + 6],
            "fx": [len(w["short_fx"]) + 6],
            "dividends": [len(w["short_div"]) + 15 + 4],
            "drawdown": [len(w["short_dd_wait"]), len(w["short_dd_peak"]),
                         len(w["short_dd_below"]) + 6],
        }  # fmt: skip
    assert list(paths) == list(layout.SIGNAL_KEYS)
    assert {key: max(lengths) for key, lengths in paths.items() if max(lengths) >= 30} == {}
