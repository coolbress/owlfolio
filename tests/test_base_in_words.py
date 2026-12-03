"""Headings and messages name the base currency, in the build's language (#38).

Seams: `labels.in_base` under `money.base_currency` and `labels.language`, and blank
builds saved and read back (cell text). The KRW build's words are pinned by the stored
digests, unchanged by this except where a word left the dollar.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from openpyxl import load_workbook

from owlfolio.money import base_currency
from owlfolio.sheet.labels import BASE_MARK, KIND_NAMES, in_base, language
from owlfolio.sheet.workbook import build_workbook
from owlfolio.trades import Kind


@pytest.mark.parametrize(
    ("base", "korean", "english"),
    [
        ("KRW", "현금 원으로, 원을 받았습니다 (원) 원화", "Cash in KRW (KRW)"),
        ("USD", "현금 달러로, 달러를 받았습니다 (달러) 달러화", "Cash in USD (USD)"),
        ("JPY", "현금 엔으로, 엔을 받았습니다 (엔) 엔화", "Cash in JPY (JPY)"),
        ("EUR", "현금 유로로, 유로를 받았습니다 (유로) 유로화", "Cash in EUR (EUR)"),
    ],
)
def test_the_mark_names_the_base_with_the_right_particle(
    base: str, korean: str, english: str
) -> None:
    with base_currency(base):
        with language("ko"):
            assert in_base("현금 ¤으로, ¤을 받았습니다 (¤) ¤화") == korean
            assert in_base(("a", ("¤화",))) == ("a", (korean.split()[-1],))  # a row of rows
        with language("en"):
            assert in_base("Cash in ¤ (¤)") == english


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_a_usd_build_names_the_dollar_where_it_named_the_won(lang: str, tmp_path: Path) -> None:
    build_workbook(lang=lang, base="USD").save(tmp_path / "usd.xlsx")
    wb = load_workbook(tmp_path / "usd.xlsx")
    text = [str(c.value) for ws in wb.worksheets for row in ws.iter_rows() for c in row
            if isinstance(c.value, str)]  # fmt: skip
    assert [t for t in text if BASE_MARK in t] == []
    won, dollar = ("(원)", "(달러)") if lang == "ko" else ("(KRW)", "(USD)")
    assert [t for t in text if won in t] == []
    assert len([t for t in text if dollar in t]) > 20


@pytest.mark.parametrize("base", ["KRW", "USD"])
def test_an_english_build_calls_a_base_currency_stock_domestic(base: str, tmp_path: Path) -> None:
    """The class of a stock in the base is `Domestic stocks` in every base (#47): the
    drop-down offers it and the holdings' class formula writes it; no text says Korean."""
    build_workbook(lang="en", base=base).save(tmp_path / "en.xlsx")
    wb = load_workbook(tmp_path / "en.xlsx")
    lists = [str(dv.formula1) for dv in wb["Input"].data_validations.dataValidation]
    assert '"Domestic stocks,Foreign stocks,ETF,Bonds,Options,Other"' in lists
    text = [str(c.value) for ws in wb.worksheets for row in ws.iter_rows() for c in row
            if isinstance(c.value, str)]  # fmt: skip
    assert any('"Domestic stocks"' in t for t in text)  # the holdings' class formula
    assert [t for t in text + lists if "Korean stocks" in t] == []


def test_the_trade_types_keep_their_names_in_every_base() -> None:
    with language("ko"), base_currency("USD"):
        assert KIND_NAMES[Kind.FX_BUY] == "환전(원→외화)"
