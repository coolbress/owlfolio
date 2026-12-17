"""The dashboard's warning line shows the first warning and counts the rest (#300).

The line (B2:O2) is one row high and does not wrap, so several warnings joined ran past
its end unseen. Each kind of warning now has a cell of its own on the lists sheet; the
line shows the first that applies, after "경고 N건 (맨 아래) · " / "N warnings · " when
there is more than one (#342), and the list at the bottom of the dashboard shows every
one. `owl_warning`, which the app reads, keeps every warning in full, joined in the same
order as before.
"""

from __future__ import annotations

import pytest
from openpyxl.worksheet.worksheet import Worksheet

from owlfolio.sheet import layout
from owlfolio.sheet.labels import DASHBOARD, SHORT, Sheet, language, sheet_name
from owlfolio.sheet.sheets import dashboard
from owlfolio.sheet.sheets.contract import ENTRIES
from owlfolio.sheet.sheets.guide import PAD_PX, WIDTH_PX, _lines, _pixels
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


#: The count before the first warning when there is more than one (#342, decided
#: 2026-12-11); English drops "(below)", which pushed a long first warning past O.
PREFIX = {"ko": "경고 2건 (맨 아래) · ", "en": "2 warnings · "}


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_line_counts_the_warnings_before_the_first(builds: Builds, lang: str) -> None:
    wb = builds.read(lang)
    with language(lang):
        ws = wb[sheet_name(Sheet.DASHBOARD)]
        line = str(ws[layout.WARNING.a1].value)
        kinds = layout.WARNING_KINDS.ref()
        more, more_end = DASHBOARD["more_warnings"], DASHBOARD["more_warnings_end"]
    assert more + "2" + more_end == PREFIX[lang]
    assert line == (
        f'=IFNA(LET(w,FILTER({kinds},IFERROR({kinds}<>"",TRUE)),n,ROWS(w),'
        f'IF(n>1,"{more}"&n&"{more_end}","")&TRIM(INDEX(w,1))),"")'
    )
    assert ws.row_dimensions[layout.WARNING.row].height == 18  # the row keeps its height
    assert not ws[layout.WARNING.a1].alignment.wrap_text


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_bottom_of_the_dashboard_lists_every_warning(builds: Builds, lang: str) -> None:
    """The warnings that apply, one a row from the top, under a heading shown only when
    there is one."""
    wb = builds.read(lang)
    with language(lang):
        ws = wb[sheet_name(Sheet.DASHBOARD)]
        kinds = layout.WARNING_KINDS.ref()
        heading = DASHBOARD["all_warnings"]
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


#: The longest code the samples use (`NYSEARCA:SCHD`), named three times on a line.
LONG_CODE = "NYSEARCA:SCHD"
#: The foreign currencies there can be at most: every rate slot but the base's.
FOREIGN = layout.CURRENCY_SLOTS - 1


def _longest(lang: str, currencies: int) -> list[str]:
    """Each kind's longest text, in the line's order (`dashboard.warning_kinds`), trimmed as
    the line trims it: counts at 999, three codes named and 99 more (long codes; currency
    codes past the rate slots for the uncounted, #365), and `currencies` named by the kinds
    with a sentence per currency."""
    with language(lang):
        d, s = dict(DASHBOARD), dict(SHORT)
    more = s["more"] + "99" + s["more_end"]
    named = ", ".join([LONG_CODE] * 3) + more
    day = "2026-12-11"
    traded = d["trade_rate"] + "GBP" + d["trade_rate_mid"] + day + d["trade_rate_end"]
    saved = d["saved_rate"] + "GBP" + d["saved_rate_mid"] + day + d["saved_rate_end"]
    return [
        t.strip()
        for t in (
            d["wrong_qty"] + "999" + d["wrong_qty_end"],
            d["no_amount"] + "999" + d["no_amount_end"],
            d["uncounted"] + "SEK, DKK, NOK" + more + d["uncounted_end"],
            d["no_price"] + "999" + d["no_price_end"],
            d["no_rate"],
            traded * currencies,
            saved * currencies,
            d["saved"] + "999" + d["saved_end"],
            s["dash"] + named + s["dash_end"],
            s["at_cost"] + named + s["at_cost_end"],
            s["unknown"] + named + s["unknown_end"],
        )
    ]


def _width(ws: Worksheet) -> float:
    return float(sum(ws.column_dimensions[c].width for c in "BCDEFGHIJKLMNOPQRSTUVWXY"))


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_count_shows_and_a_bounded_first_warning_fits_after_it(
    builds: Builds, lang: str
) -> None:
    """The count comes first, so it shows whatever the first warning (#342). A first
    warning has more after it only when it is not the last kind; each such kind, with one
    currency sentence at most, fits whole after the count. Before #342 the count followed
    the first warning and was cut at O after the longest (about 1,245 px of 1,170)."""
    with language(lang):
        ws = builds.read(lang)[sheet_name(Sheet.DASHBOARD)]
    room = _width(ws) * WIDTH_PX - PAD_PX
    nine = PREFIX[lang].replace("2", str(layout.WARNING_KINDS.rows))
    assert _pixels(nine, ws["B3"].font.sz) <= room
    firsts = _longest(lang, 1)[:-1]
    assert len(firsts) == layout.WARNING_KINDS.rows - 1
    for first in firsts:
        assert _pixels(nine + first, ws["B3"].font.sz) <= room, first


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_each_kind_alone_fits_whole_on_the_line(builds: Builds, lang: str) -> None:
    """A warning alone on the line has no count before it, and the line does not wrap
    (#365): each kind, at its longest with one currency sentence, ends before O. Before
    #365 the English unknown-currency kind ran to about 1,310 px of 1,212, and the codes
    past the rate slots, every one named, ran past O from about 22 in English."""
    with language(lang):
        ws = builds.read(lang)[sheet_name(Sheet.DASHBOARD)]
    room = _width(ws) * WIDTH_PX - PAD_PX
    for alone in _longest(lang, 1):
        assert _pixels(alone, ws["B3"].font.sz) <= room, alone


#: Lines a bottom row of a given height shows at 9 points (26 held two in #300).
LINE_PX = 13


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_no_bottom_row_is_cut(builds: Builds, lang: str) -> None:
    """The k-th row of the bottom list holds the k-th kind that applies, so any kind from
    the k-th on (#342). A kind naming a sentence per currency runs to five lines with every
    foreign currency named; the rows it can reach are tall enough for it."""
    with language(lang):
        ws = builds.read(lang)[sheet_name(Sheet.DASHBOARD)]
        kinds, d = dashboard.warning_kinds(), dict(DASHBOARD)
    # `_longest` follows the line's order: the per-currency kinds are where it puts them.
    assert f'"{d["trade_rate_end"]}"' in kinds[5]
    assert f'"{d["saved_rate_end"]}"' in kinds[6]
    longest = _longest(lang, FOREIGN)
    rows = layout.WARNING_LIST
    for k in range(1, rows.rows + 1):
        height = ws.row_dimensions[rows.first_row + k - 1].height
        lines = max(_lines(text, _width(ws), 9) for text in longest[k - 1 :])
        assert lines * LINE_PX <= height, (k, lines, height)
        assert height <= 68  # no taller than the longest needs


def test_the_gain_bars_stand_where_the_draft_has_them() -> None:
    """Four rows under the block's heading and figure, the total on row 50 (#498)."""
    assert layout.GAIN_BARS.a1 == "B46:K49"
