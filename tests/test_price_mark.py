"""The holdings view marks a price that is not a live quote (#301): beside the price, in the
"today" column, a typed price reads "Manual price" with its settings date and a saved price
reads "Saved price". Google Sheets is not run: the tests read the built sheet's words, formulas
and widths."""

from __future__ import annotations

import pytest

from owlfolio.sheet import layout
from owlfolio.sheet.context import new_build
from owlfolio.sheet.labels import GUIDE_STUCK_ROWS, HOLDINGS_VIEW, Sheet, language
from owlfolio.sheet.layout import Hold, Set
from owlfolio.sheet.sheets import holdings_view
from owlfolio.sheet.sheets.guide import PAD_PX, WIDTH_PX, _pixels
from owlfolio.sheet.style import DOWN, MUTED, UP

FIRST, LAST = layout.HV_HELD.first_row, layout.HV_HELD.last_row
WORDS = {"ko": ("수동 현재가", "저장 시세"), "en": ("Manual price", "Saved price")}
#: The estimate is not Google Sheets: #341's words passed it and were still cut there.
MARGIN = 1.1


def _view(lang: str):  # type: ignore[no-untyped-def]
    with language(lang):
        ctx = new_build()
        holdings_view.build(ctx)
        return ctx[Sheet.HOLDINGS_VIEW]


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_each_held_row_marks_a_manual_or_saved_price_beside_it(lang: str) -> None:
    ws = _view(lang)
    manual, saved = WORDS[lang]
    with language(lang):  # the sheets' names in the references
        _assert_marks(ws, manual, saved)


def _assert_marks(ws, manual: str, saved: str) -> None:  # type: ignore[no-untyped-def]
    for r in (FIRST, LAST):
        formula = str(ws[f"F{r}"].value)  # "today", fifth since #347
        pick = f"INDEX({layout.holdings(Hold.MANUAL)},$R{r})"
        # A held row's (#347: a sold-out row shows its dividends there).
        assert formula.startswith(f'=IF($S{r}=1,IF({pick}<>"","{manual}"'), formula
        assert (
            f"INDEX({layout.settings(Set.PRICE_DATE)},INDEX({layout.holdings(Hold.SET_ROW)}"
            in formula
        )
        assert 'IF(ISNUMBER(d)," "&TEXT(d,"yyyy-mm-dd"),"")' in formula  # a date only
        assert f'IF(INDEX({layout.holdings(Hold.USING_SAVED)},$R{r})=1,"{saved}"' in formula
        # A live quote's row shows today's change as before.
        assert f'"{saved}",INDEX({layout.holdings(Hold.CHANGE)},$R{r}))),IF($S{r}=4,' in formula


def test_a_live_quotes_cell_keeps_its_look() -> None:
    c = _view("ko")[f"F{FIRST}"]
    assert c.number_format == holdings_view.SIGNED_PCT
    assert c.alignment.horizontal == "right"
    assert c.font.sz == 10


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_longest_mark_fits_the_column(lang: str) -> None:
    ws = _view(lang)
    longest = f"{WORDS[lang][0]} 2026-12-31"  # the price cell keeps its own width
    room = ws.column_dimensions["F"].width * WIDTH_PX - PAD_PX
    assert _pixels(longest, ws[f"F{FIRST}"].font.sz) * MARGIN <= room, longest
    assert ws.column_dimensions["O"].width == 16  # the price, in O since #347


def test_the_mark_is_muted_and_not_coloured_as_a_rise_or_fall() -> None:
    ws = _view("ko")
    rules = {str(cf.sqref): cf.rules for cf in ws.conditional_formatting}
    g = rules[f"F{FIRST}:F{layout.HV_BLOCK.last_row}"]  # held or sold out (#347)
    assert [r.formula for r in g] == [[f"AND($S{FIRST}=1,ISTEXT(F{FIRST}))"],
                                      [f"AND(ISNUMBER(F{FIRST}),F{FIRST}>0)"],
                                      [f"AND(ISNUMBER(F{FIRST}),F{FIRST}<0)"]]  # fmt: skip
    assert [r.dxf.font.color.rgb[-6:] for r in g] == [MUTED, UP, DOWN]


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_guide_says_what_the_mark_means(lang: str) -> None:
    with language(lang):
        rows = " ".join(" ".join(row) for row in GUIDE_STUCK_ROWS)
        assert all(word in rows for word in WORDS[lang])
        assert HOLDINGS_VIEW["manual"] == WORDS[lang][0]
        assert HOLDINGS_VIEW["saved"] == WORDS[lang][1]
