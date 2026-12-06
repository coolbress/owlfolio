"""The currency view ("통화·환전") equals the old builder's, blank and sample."""

from __future__ import annotations

import unicodedata
from pathlib import Path

import pytest
from openpyxl.worksheet.worksheet import Worksheet

from old_build import KINDS, built_digest, stored_digest
from owlfolio.money import base_currency
from owlfolio.sheet import layout
from owlfolio.sheet.context import new_build
from owlfolio.sheet.labels import CURRENCY_VIEW, DASHBOARD, Sheet, language
from owlfolio.sheet.sheets import currency_view, dashboard


@pytest.mark.parametrize("kind", KINDS)
def test_currency_view_equals_the_old_build(kind: str, tmp_path: Path) -> None:
    built = built_digest(currency_view.build, Sheet.CURRENCY_VIEW, kind, tmp_path)
    assert built == stored_digest(Sheet.CURRENCY_VIEW, kind)


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_rate_card_names_the_exchange_its_rate_comes_from(lang: str) -> None:
    """#112's Google Sheets check: the rate card said "구글 금융 환율" under a rate taken
    from an exchange row. It says "2026-06-01 환전의 환율" then, as the rate trend does,
    and that fits the card (Hangul counted twice, a column's width less one each side)."""
    with language(lang):
        ctx = new_build()
        currency_view.build(ctx)
        ws, words = ctx[Sheet.CURRENCY_VIEW], dict(CURRENCY_VIEW)
    sub = str(ws["I5"].value)
    assert f'="","{words["rate_sub"]}",TEXT(' in sub
    assert sub.endswith(f'"yyyy-mm-dd")&"{words["trade_rate"]}")')
    shown = "2026-06-01" + words["trade_rate"]
    card = sum(ws.column_dimensions[c].width for c in "IJ")
    assert _width(shown) <= card - 2, shown


@pytest.mark.parametrize(("base", "per_100"), [("KRW", True), ("JPY", True), ("USD", False)])
def test_the_trend_title_names_100_jpy_only_where_it_applies(base: str, per_100: bool) -> None:
    """A dollar build holding yen shows "1 USD = 150.00 JPY": its title says no 100 JPY."""
    with base_currency(base):  # as `build_workbook` builds
        ctx = new_build(base=base)
        currency_view.build(ctx)
    title = str(ctx[Sheet.CURRENCY_VIEW]["B26"].value)
    assert title.startswith(CURRENCY_VIEW["trend"])
    assert ("100 JPY" in title) is per_100


def _width(text: str) -> int:
    """Characters, Hangul counted twice."""
    return sum(2 if unicodedata.east_asian_width(ch) == "W" else 1 for ch in text)


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_rates_with_both_codes_fit_where_they_are_shown(lang: str) -> None:
    """#47: "1 USD = 1,400.00 KRW", the won and the yen per 100 JPY. The longest pair
    (100 JPY, an amount up to 9,999.99) fits the cards' labels, the trend rows' C:D and the
    dashboard's FX sentence, a column's width less one each side."""
    with language(lang):
        ctx = new_build()
        currency_view.build(ctx)
        dashboard.build(ctx)
        view, board = ctx[Sheet.CURRENCY_VIEW], ctx[Sheet.DASHBOARD]
        words, said = dict(CURRENCY_VIEW), dict(DASHBOARD)

    def room(ws: Worksheet, cols: str) -> float:
        return sum(ws.column_dimensions[c].width for c in cols) - 2

    for at in ("G8", "E18", "H18", "I18"):  # the headings over a rate, each line in a column
        lines = str(view[at].value).split("\n")
        assert [w for w in lines if _width(w) > room(view, at[0])] == [], lines
    pair = words["pair"].format(n=100, a="JPY", b="KRW")
    for at in (words["rate_now_at"], words["avg_at"]):
        assert _width(at + pair) <= room(view, "IJ"), at + pair
    assert '&" = "&TEXT(' in str(view[f"C{layout.CV_TREND_FIRST}"].value)
    assert _width("100 JPY = 9,999.99 KRW") <= room(view, "CD")
    sentence = (said["fx_share"] + "100.0%" + said["is"]
                + said["fx_rate"].format(n=100, a="JPY", b="KRW", avg="9,999.99", now="9,999.99")
                + "+99.9%" + said["fx_end"])  # fmt: skip
    assert _width(sentence) <= room(board, "DEFGHIJKLMNO"), sentence


@pytest.mark.parametrize(("lang", "width"), [("ko", 14), ("en", 12)])
def test_the_realised_fx_heading_fits_its_column(lang: str, width: float) -> None:
    """#146: `실현 환차손익` is a syllable longer than `실현 환차익` and was cut in K, 12
    wide. Each line of the Korean exchanges table's K heading fits the column, a Hangul
    syllable taken as 13 pixels (`test_language`); English, whose headings
    `test_every_english_heading_shows_whole` measures, keeps its 12."""
    from test_language import CHAR_PX, HANGUL_PX, PAD_PX, WIDTH_PX

    with language(lang):
        ctx = new_build()
        currency_view.build(ctx)
        ws = ctx[Sheet.CURRENCY_VIEW]
    assert ws.column_dimensions["K"].width == width
    for line in str(ws["K18"].value).split("\n") if lang == "ko" else []:
        px = sum(HANGUL_PX if unicodedata.east_asian_width(ch) == "W" else CHAR_PX
                 for ch in line) + PAD_PX  # fmt: skip
        assert px <= width * WIDTH_PX, line
