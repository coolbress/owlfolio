"""The dashboard's warning line shows the first warning and counts the rest (#300).

The line (B2:O2) is one row high and does not wrap, so several warnings joined ran past
its end unseen. Each kind of warning now has a cell of its own on the lists sheet; the
line shows the first that applies and "외 N건" / "and N more", pointing to the list at the
bottom of the dashboard, which shows every one. `owl_warning`, which the app reads, keeps
every warning in full, joined in the same order as before.
"""

from __future__ import annotations

import pytest

from owlfolio.sheet import layout
from owlfolio.sheet.labels import DASHBOARD, SHORT, Sheet, language, sheet_name
from owlfolio.sheet.sheets import dashboard
from owlfolio.sheet.sheets.contract import ENTRIES
from owlfolio.sheet.sheets.guide import PAD_PX, WIDTH_PX, _pixels
from shared_builds import Builds


def _kind_cells() -> list[str]:
    k = layout.WARNING_KINDS
    return [f"{k.first_col}{r}" for r in range(k.first_row, k.last_row + 1)]


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_owl_warning_carries_every_warning_in_full(builds: Builds, lang: str) -> None:
    """The name the app reads points at a cell joining every kind, in the line's order;
    each kind's cell holds that kind's formula as the old joined line had it."""
    (entry,) = [e for e in ENTRIES if e.name == "owl_warning"]
    assert entry.source == layout.WARNING_FULL
    assert layout.WARNING_FULL.on is Sheet.LISTS
    wb = builds.read(lang)
    with language(lang):
        lists = wb[sheet_name(Sheet.LISTS)]
        kinds = dashboard.warning_kinds()
    assert lists[layout.WARNING_FULL.a1].value == "=" + "&".join(_kind_cells())
    assert len(kinds) == layout.WARNING_KINDS.rows
    assert [lists[c].value for c in _kind_cells()] == [f"={k}" for k in kinds]


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_line_shows_the_first_warning_and_counts_the_rest(builds: Builds, lang: str) -> None:
    wb = builds.read(lang)
    with language(lang):
        ws = wb[sheet_name(Sheet.DASHBOARD)]
        line = str(ws[layout.WARNING.a1].value)
        kinds = layout.WARNING_KINDS.ref()
        more, more_end = DASHBOARD["more_warnings"], DASHBOARD["more_warnings_end"]
    assert line == (
        f'=IFNA(LET(w,FILTER({kinds},IFERROR({kinds}<>"",TRUE)),n,ROWS(w),'
        f'TRIM(INDEX(w,1))&IF(n>1,"{more}"&(n-1)&"{more_end}","")),"")'
    )
    assert ws.row_dimensions[layout.WARNING.row].height == 18  # the row keeps its height
    assert not ws[layout.WARNING.a1].alignment.wrap_text


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_bottom_of_the_dashboard_lists_every_warning(builds: Builds, lang: str) -> None:
    """The warnings that apply, one a row from the top, under a heading shown only when
    there is one; the line's pointer names this place, not a sheet."""
    wb = builds.read(lang)
    with language(lang):
        ws = wb[sheet_name(Sheet.DASHBOARD)]
        kinds = layout.WARNING_KINDS.ref()
        heading, end = DASHBOARD["all_warnings"], DASHBOARD["more_warnings_end"]
        full = layout.WARNING_FULL.ref()
    rows = layout.WARNING_LIST
    assert rows.rows == layout.WARNING_KINDS.rows
    assert rows.last_row == layout.DASH_LAST_ROW
    assert ws[f"B{rows.first_row - 1}"].value == f'=IF({full}="","","{heading}")'
    for k in range(1, rows.rows + 1):
        cell = ws[f"B{rows.first_row + k - 1}"]
        # A kind that errs counts as one: the error shows, as on the joined line.
        found = f'FILTER({kinds},IFERROR({kinds}<>"",TRUE))'
        assert cell.value == f'=IF({k}>IFNA(ROWS({found}),0),"",INDEX({found},{k}))'
        assert cell.alignment.wrap_text
    # The pointer names this place; English, short of room, says only that it is below.
    assert heading in end if lang == "ko" else end == " more below."


#: The longest code the samples use (`NYSEARCA:SCHD`), named three times on a line.
LONG_CODE = "NYSEARCA:SCHD"


def test_the_english_count_shows_whole_after_the_longest_first_warning(builds: Builds) -> None:
    """Seen in Google Sheets (2026-12-11): "… on the input sheet.  And 2 more: see All
    warnin" was cut at O; the width estimate puts that cut at the same place. The count
    follows only a kind that is not the last, and at most 8 more follow. The longest such
    first warning is "sold more than bought" naming three long codes and 99 more, or the
    wrong-quantity rows (999 of them); with the most the count can say, it fits B:O."""
    wb = builds.read("en")
    with language("en"):
        ws = wb[sheet_name(Sheet.DASHBOARD)]
        d, s = dict(DASHBOARD), dict(SHORT)
    room = sum(ws.column_dimensions[c].width for c in "BCDEFGHIJKLMNO") * WIDTH_PX - PAD_PX
    named = ", ".join([LONG_CODE] * 3) + s["more"] + "99" + s["more_end"]
    firsts = (s["dash"] + named + s["dash_end"], d["wrong_qty"] + "999" + d["wrong_qty_end"])
    tail = d["more_warnings"] + str(layout.WARNING_KINDS.rows - 1) + d["more_warnings_end"]
    for first in firsts:
        shown = first.strip() + tail  # the line trims the first warning
        assert _pixels(shown, 9) <= room, shown


def test_the_parts_total_stays_where_it_was() -> None:
    assert layout.PARTS_TOTAL_ROW == layout.PARTS.last_row + 1 == 42
