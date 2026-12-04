"""The currency view ("통화·환전") equals the old builder's, blank and sample."""

from __future__ import annotations

import unicodedata
from pathlib import Path

import pytest

from old_build import KINDS, built_digest, stored_digest
from owlfolio.sheet.context import new_build
from owlfolio.sheet.labels import CURRENCY_VIEW, Sheet, language
from owlfolio.sheet.sheets import currency_view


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
    width = sum(2 if unicodedata.east_asian_width(ch) == "W" else 1 for ch in shown)
    card = sum(ws.column_dimensions[c].width for c in "IJ")
    assert width <= card - 2, shown
