"""The annualized return is not annualized while the record is under a year (#290): until
the first cash flow is 365 days old, the cell holds the plain return since then and its
caption says why, on the dashboard and the performance sheet alike. The reference
calculation has no annualized return: the values are checked in Google Sheets."""

from __future__ import annotations

import pytest

from owlfolio.sheet import layout
from owlfolio.sheet.labels import DASHBOARD, PERFORMANCE, Sheet, language, sheet_name
from owlfolio.sheet.layout import Tx
from owlfolio.sheet.sheets import contract
from shared_builds import Builds


def short() -> str:
    days, flows = layout.trades(Tx.FLOW_DAY), layout.trades(Tx.FLOW)
    return f'TODAY()-MINIFS({days},{flows},"<>0")<365'


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_cell_holds_the_plain_return_under_a_year(builds: Builds, lang: str) -> None:
    wb = builds.read(lang)
    with language(lang):
        cell = wb[sheet_name(Sheet.LISTS)][layout.XIRR.a1]
        # The gain over all the money put in, so a withdrawal does not shrink the base.
        gain = f"{layout.TOTAL.ref()}-{layout.NET_IN.ref()}"
        put_in = f'-SUMIF({layout.trades(Tx.FLOW)},"<0")'
        plain = f'LET(i,{put_in},IF(i<=0,"",({gain})/i))'
        expected_start = f"=IFERROR(IF({short()},{plain},XIRR("
    assert str(cell.value).startswith(expected_start)


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_both_captions_say_the_record_is_too_short(builds: Builds, lang: str) -> None:
    """The dashboard's card (S8) and the performance sheet's (G5) read the same cell, so
    both switch their caption on the same test."""
    wb = builds.read(lang)
    with language(lang):
        captions = {
            Sheet.DASHBOARD: ("S8", DASHBOARD),
            Sheet.PERFORMANCE: ("G5", PERFORMANCE),
        }
        for which, (a1, t) in captions.items():
            cell = wb[sheet_name(which)][a1]
            assert cell.value == f'=IF({short()},"{t["xirr_short"]}","{t["xirr_sub"]}")'


def test_the_app_reads_the_dashboards_caption_by_name() -> None:
    """`owl_xirr_note` is the dashboard's caption cell itself (#541), so the app shows the
    same words the card does, and the two texts differ in each language."""
    entry = {e.name: e for e in contract.ENTRIES}["owl_xirr_note"]
    assert (entry.source, entry.app) == (layout.Cell(Sheet.DASHBOARD, "S", 8), "read")
    for lang in ("ko", "en"):
        with language(lang):
            assert DASHBOARD["xirr_short"] != DASHBOARD["xirr_sub"]
