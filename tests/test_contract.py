"""The contract sheet and its names: what the app reads and writes, whatever the language (#37).

Seams: the built workbook, saved and read back (its defined names and the contract
sheet's cells), and `owlfolio layout --json` run as a process. Reading the names
through the Sheets API from the real template is not done here.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
from openpyxl import Workbook

from owlfolio.sheet import labels_en, layout
from owlfolio.sheet.digest import cells
from owlfolio.sheet.labels import SHEET_NAMES, Sheet
from owlfolio.sheet.layout import Area, Cell
from owlfolio.sheet.sheets.contract import CONTRACT_VERSION, ENTRIES, OWN
from owlfolio.trades import SHEET_KINDS
from shared_builds import Builds
from test_layout import SCRIPT_POSITIONS

#: The core values one by one: the old script read their column (`layout.CORE`) whole.
CORE_CELLS = [
    layout.TRACK_CASH, layout.TOTAL, layout.NET_IN, layout.XIRR, layout.SP500, layout.KOSPI,
    layout.FROM_PEAK, layout.FIRST_DAY, layout.TWR, layout.MAX_DRAWDOWN,
]  # fmt: skip
#: What the old scripts wrote, and the live rates the record script read to save them. The
#: manual rates they wrote are gone (#47, version 7): no rate is typed.
WRITTEN: list[Cell | Area] = [
    layout.TRADE_COLS, layout.TICKER_SETTINGS, layout.TICKER_PRICE_DATES,
    layout.GOAL, layout.CONTRIBUTION, layout.SAVE_RATES, layout.HOLDING_SAVED,
    layout.CURRENCY_SAVED,
    layout.CURRENCY_SAVED_DAYS,
    layout.RECORD, layout.HOLDING_READ, layout.CURRENCY_READ,
    layout.TRADE_CHECKS, layout.TRADE_CHECK_LEVELS,
    Area(Sheet.CURRENCIES, layout.CURRENCY_LIVE, 5, layout.CURRENCY_LIVE, 16),
]  # fmt: skip
#: The dashboard's six verdicts: 1 warn, 2 note, 3 good.
VERDICTS = [Cell(Sheet.DASHBOARD, "B", row) for row in range(21, 27)]
#: The warning line's cell (B2) the old scripts read now shows the first warning and a count;
#: every warning in full, which the name has always carried, has a cell of its own (#300).
REQUIRED: list[Cell | Area] = [
    layout.WARNING_FULL if pos == layout.WARNING else pos
    for _, _, pos in SCRIPT_POSITIONS
    if isinstance(pos, Cell | Area) and pos != layout.CORE
]
REQUIRED += [*CORE_CELLS, *WRITTEN, *VERDICTS, layout.MADE, layout.HOLDING_NO_QUOTE]
REQUIRED += [layout.BENCH_CHANGE, layout.BENCH_NAME]  # the chosen index, added in #48
#: Home's small values, added in #493.
REQUIRED += [layout.RETURN_RATE, layout.TODAY_CHANGE, layout.TODAY_CHANGE_RATE,
             layout.CLASS_SHARES, layout.SIGNAL_SHORT, layout.PARTS_SHARE]  # fmt: skip
REQUIRED += [layout.WEEKLY_ASSETS]  # the weekly series, added in #494
REQUIRED += [layout.WEEKLY_BENCHMARK, layout.BENCH_CHANGE_5Y]  # added in #495
REQUIRED += [layout.STATS_PORTFOLIO, layout.STATS_BENCHMARK, layout.STATS_DIFFERENCE,
             layout.RETURN_DIFFERENCE]  # added in #496  # fmt: skip
REQUIRED += [layout.REALIZED_BY_MONTH]  # added in #497
REQUIRED += [layout.XIRR_NOTE]  # the annualized return's caption, added in #541

ONE_REF = r"'[^']+'!\$[A-Z]+\$\d+(?::\$[A-Z]+\$\d+)?"


@pytest.fixture(scope="module")
def books(builds: Builds) -> dict[str, Workbook]:
    return {lang: builds.read(lang) for lang in ("ko", "en")}


def _names(wb: Workbook) -> dict[str, str]:
    return {name: str(d.attr_text) for name, d in wb.defined_names.items()}


def _target(wb: Workbook, name: str) -> tuple[str, str]:
    """The sheet and the A1 range a name points at."""
    sheet, a1 = _names(wb)[name].rsplit("!", 1)
    return sheet.strip("'").replace("''", "'"), a1.replace("$", "")


def _source(wb: Workbook, name: str) -> str:
    """What a name holds: its own range for a write, the range its mirror refers to for a read."""
    sheet, a1 = _target(wb, name)
    if sheet != SHEET_NAMES[Sheet.CONTRACT] and sheet != "App contract":
        return _names(wb)[name]
    first = wb[sheet][a1.split(":")[0]].value
    match = re.fullmatch(rf"=(?:ARRAYFORMULA\()?({ONE_REF})\)?", str(first))
    assert match, f"{name}: {first!r}"
    return match.group(1)


def test_the_names_hold_exactly_the_positions_the_old_scripts_used(
    books: dict[str, Workbook],
) -> None:
    wb = books["ko"]
    held = {_source(wb, name) for name in _names(wb) if name not in OWN}
    assert [pos for pos in REQUIRED if pos.ref() not in held] == []
    assert held - {pos.ref() for pos in REQUIRED} == set()


def _in_english(text: str) -> str:
    """A Korean build's reference with each sheet named as the English build names it."""
    for which, korean in SHEET_NAMES.items():
        text = text.replace(f"'{korean}'!", f"'{labels_en.SHEET_NAMES[which]}'!")
    return text


def _cells(wb: Workbook, lang: str) -> dict[str, object]:
    ws = wb["앱 계약" if lang == "ko" else "App contract"]
    return {c.coordinate: c.value for row in ws.iter_rows() for c in row if c.value is not None}


def test_the_names_are_the_same_in_both_builds_and_point_at_the_same_content(
    books: dict[str, Workbook],
) -> None:
    ko, en = _names(books["ko"]), _names(books["en"])
    assert {n: _in_english(ref) for n, ref in ko.items()} == en
    ko_cells, en_cells = _cells(books["ko"], "ko"), _cells(books["en"], "en")
    language = _target(books["ko"], "owl_language")[1]
    assert (ko_cells.pop(language), en_cells.pop(language)) == ("ko", "en")
    assert {at: _in_english(str(v)) for at, v in ko_cells.items()} == {
        at: str(v) for at, v in en_cells.items()
    }


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_contract_sheet_is_hidden_and_holds_only_references(
    books: dict[str, Workbook], lang: str
) -> None:
    wb = books[lang]
    ws = wb["앱 계약" if lang == "ko" else "App contract"]
    assert ws.sheet_state == "hidden"
    version = _target(wb, "owl_contract_version")[1]
    assert ws[version].value == CONTRACT_VERSION == 8
    # Version 8 (#47): ② and ③ are written on the settings sheet, not beside the trades.
    on = "설정" if lang == "ko" else "Settings"
    moved = ("owl_ticker_settings", "owl_goal", "owl_contribution", "owl_save_rates")
    assert {_target(wb, name)[0] for name in moved} == {on}
    cells = _cells(wb, lang)
    headings = {at: v for at, v in cells.items() if at[-1] == "1" and at[-2].isalpha()}
    # Every read is mirrored but the trade rows' checks, which lie beside the trades (#153).
    reads = [e for e in ENTRIES if e.app == "read" and e.mirrored]
    assert {e.name for e in ENTRIES if not e.mirrored} == {
        "owl_trade_checks", "owl_trade_check_levels",
    }  # fmt: skip
    assert set(headings.values()) == set(OWN) | {e.name for e in reads}
    rest = {at: str(v) for at, v in cells.items() if at not in headings}
    assert rest.pop(version) == "8"
    assert rest.pop(_target(wb, "owl_language")[1]) == lang
    assert rest.pop(_target(wb, "owl_base_currency")[1]) == "KRW"
    pattern = rf"=(?:{ONE_REF}|ARRAYFORMULA\({ONE_REF}\))"
    assert [f"{at}: {v}" for at, v in rest.items() if not re.fullmatch(pattern, v)] == []
    assert all(_target(wb, e.name)[0] == ws.title for e in reads)


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_owl_total_gain_mirrors_the_made_figure_in_the_base_and_adds_no_formula(
    books: dict[str, Workbook], lang: str
) -> None:
    wb = books[lang]
    on, a1 = _target(wb, "owl_total_gain")
    source = _source(wb, "owl_total_gain")
    assert wb[on][a1].value == f"={source}"  # a reference, not a second subtraction
    sheet, cell = source.rsplit("!", 1)
    # The lists sheet's figure, in the base always: the dashboard's card shows it in the
    # currency picked on the band (#501) and is not what the app reads.
    assert (sheet.strip("'"), cell) == (
        SHEET_NAMES[Sheet.LISTS] if lang == "ko" else labels_en.SHEET_NAMES[Sheet.LISTS],
        "$B$46",
    )
    assert wb[sheet.strip("'")]["B46"].value == "=$B$16-$B$17"  # worked out once


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_owl_kinds_holds_every_name_of_the_type_drop_down_in_order(
    books: dict[str, Workbook], lang: str
) -> None:
    wb = books[lang]
    sheet, a1 = _source(wb, "owl_kinds").rsplit("!", 1)
    words = [cell.value for (cell,) in wb[sheet.strip("'")][a1.replace("$", "")]]
    entry = wb["입력" if lang == "ko" else "Input"]
    first = f"{layout.In.KIND}{layout.TRADE_FIRST_ROW}"
    [dropdown] = [d for d in entry.data_validations.dataValidation if first in d.sqref]
    assert words == str(dropdown.formula1).strip('"').split(",")
    assert len(words) == len(SHEET_KINDS)
    on, mirror = _target(wb, "owl_kinds")  # what the app reads is as long as its source
    assert len(wb[on][mirror]) == len(SHEET_KINDS)


def test_layout_json_prints_the_version_and_every_name(books: dict[str, Workbook]) -> None:
    done = subprocess.run(
        [sys.executable, "-m", "owlfolio", "layout", "--json"],
        capture_output=True, text=True, check=False, cwd=Path(__file__).parent,
    )  # fmt: skip
    assert done.returncode == 0, done.stderr
    printed = json.loads(done.stdout)
    assert printed["version"] == 8
    names = printed["names"]
    assert set(names) == set(_names(books["ko"]))
    assert names["owl_total_assets"]["app"] == "read"
    assert names["owl_trades"]["app"] == "write"
    table, dates = names["owl_ticker_settings"], names["owl_manual_price_dates"]
    assert table["cols"] == 5
    assert (dates["app"], dates["rows"], dates["cols"]) == ("write", table["rows"], 1)
    rates, rate_days = names["owl_saved_rates"], names["owl_saved_rate_dates"]
    assert rates["cols"] == 2  # #130: the day is its own name, so the pair keeps its width
    assert (rate_days["app"], rate_days["rows"], rate_days["cols"]) == ("write", rates["rows"], 1)
    save = names["owl_save_rates"]  # #182: one cell the app writes, a boolean
    assert (save["app"], save["rows"], save["cols"]) == ("write", 1, 1)
    assert names["owl_holdings"]["rows"] == 200
    assert names["owl_holdings"]["cols"] == 38  # #155: the no-quote mark is outside the block
    no_quote = names["owl_holding_no_quote"]
    assert (no_quote["app"], no_quote["rows"], no_quote["cols"]) == ("read", 200, 1)
    kinds = names["owl_kinds"]
    assert (kinds["app"], kinds["rows"], kinds["cols"]) == ("read", len(SHEET_KINDS), 1)
    for name, about in names.items():
        assert about["app"] in {"read", "write"}, name
        assert about["about"], name
        assert "\n" not in about["about"], name


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_save_rates_switch_is_true_checked_labelled_and_read_by_no_formula(
    books: dict[str, Workbook], lang: str
) -> None:
    """#182: a labelled cell under `owl_contribution`, true in a blank build, true or false only."""
    wb = books[lang]
    on, a1 = _target(wb, "owl_save_rates")
    ws = wb[on]
    assert (on, a1) == (_target(wb, "owl_contribution")[0], "J7")
    assert ws[a1].value is True
    label = str(ws[f"{layout.SETTINGS_LABEL_COL}7"].value)
    assert "false" in label
    assert ("Google" if lang == "en" else "구글") in label
    [rule] = [d for d in ws.data_validations.dataValidation if a1 in d.sqref]
    assert (rule.type, rule.formula1, rule.showErrorMessage) == ("list", '"TRUE,FALSE"', True)
    # No formula reads the cell: no formula anywhere points at the settings sheet's J7.
    reading = re.compile(rf"'{re.escape(on)}'!\$?J\$?7(?!\d)")
    pointing = [
        f"{sheet.title}!{c.coordinate}"
        for sheet in wb
        for c in cells(sheet)
        if isinstance(c.value, str) and c.value.startswith("=") and reading.search(c.value)
    ]
    # The contract sheet's own name for it is a defined name, not a mirror, so nothing points.
    assert pointing == []
