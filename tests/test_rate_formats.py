"""A rate into the base reads in every base (#95): below 1 (1 KRW = 0.000757 USD) it
shows up to six decimals instead of `0.00`; in the won, where no listed currency is
worth less than one unit, every rate keeps the two decimals it had.

Seams: `money.shown` and `money.rate_text`, and the built workbook saved and read back
(number formats and formula text). How Google Sheets draws a conditional format is seen
there only.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest
from openpyxl import Workbook, load_workbook

from owlfolio.money import RATE_MARK, SMALL_RATE, WHOLE_RATES, base_currency, rate_text, shown
from owlfolio.sheet import layout
from owlfolio.sheet.labels import CURRENCIES, Sheet, language, sheet_name
from owlfolio.sheet.layout import Cur, Hist, Hold, In, Set, Tx
from owlfolio.sheet.workbook import build_workbook

SMALL = f"[<1]{SMALL_RATE};#,##0.00"
SMALL_OR_DASH = f'[=0]"-";{SMALL}'


@pytest.mark.parametrize(
    ("base", "plain", "signed"),
    [
        ("KRW", "#,##0.00", '#,##0.00;-#,##0.00;"-"'),
        ("USD", SMALL, SMALL_OR_DASH), ("EUR", SMALL, SMALL_OR_DASH),
        ("JPY", SMALL, SMALL_OR_DASH),  # 1 KRW is about 0.11 JPY
    ],
)  # fmt: skip
def test_a_rate_format_follows_the_base(base: str, plain: str, signed: str) -> None:
    with base_currency(base):
        assert shown(RATE_MARK + "#,##0.00") == plain
        assert shown(RATE_MARK + '#,##0.00;-#,##0.00;"-"') == signed
        assert shown('#,##0.00;-#,##0.00;"-"') == '#,##0.00;-#,##0.00;"-"'  # not a rate


def test_the_won_alone_has_no_rate_below_1_for_this_currency_list() -> None:
    """`WHOLE_RATES` holds for this list: USD, JPY, EUR, HKD and CNY are each worth more
    than one won. A currency worth less (VND, IDR) added here needs the won out of it."""
    assert set(CURRENCIES) == {"KRW", "USD", "JPY", "EUR", "HKD", "CNY"}
    assert sorted(WHOLE_RATES) == ["KRW"]


def test_a_rate_in_a_sentence_follows_the_base() -> None:
    with base_currency("KRW"):
        assert rate_text("x") == 'TEXT(x,"#,##0.0")'
    with base_currency("USD"):
        assert rate_text("x") == f'IF(x<1,TEXT(x,"{SMALL_RATE}"),TEXT(x,"#,##0.00"))'


@dataclass
class Built:
    wb: Workbook
    lang: str

    def format(self, which: Sheet, at: str) -> str:
        with language(self.lang):
            return str(self.wb[sheet_name(which)][at].number_format)


#: Every kind of cell that shows a rate into the base or a typed price, one of each.
RATE_CELLS = [
    (Sheet.CURRENCY_VIEW, "I4"), (Sheet.CURRENCY_VIEW, "K4"),  # the cards
    (Sheet.CURRENCY_VIEW, "G10"),  # the table's rate
    (Sheet.CURRENCY_VIEW, "E19"), (Sheet.CURRENCY_VIEW, "H19"),  # average bought, sold
    (Sheet.CURRENCY_VIEW, "I19"),  # today's, beside them
    (Sheet.CURRENCY_VIEW, f"C{layout.CV_TREND_FIRST}"),  # the trend
    (Sheet.CURRENCIES, f"{Cur.RATE}6"), (Sheet.CURRENCIES, f"{layout.CURRENCY_LIVE}6"),
    (Sheet.CURRENCIES, f"{Cur.AVG_BUY}5"), (Sheet.CURRENCIES, f"{Cur.NOW}5"),
    (Sheet.TRADES, f"{Tx.RATE}5"), (Sheet.HOLDINGS, f"{Hold.RATE}5"),
    (Sheet.INPUT, f"{In.RATE}5"), (Sheet.INPUT, f"{layout.MANUAL_FX.last_col}9"),
    # A typed price, which is an exchange row's rate, and where it is shown again.
    (Sheet.INPUT, f"{In.PRICE}5"), (Sheet.INPUT, f"{Set.MANUAL}{layout.TICKER_SETTINGS.first_row}"),
    (Sheet.HISTORY, f"{Hist.PRICE}{layout.HISTORY_FIRST_ROW}"),
    (Sheet.HOLDINGS, f"{Hold.MANUAL}5"), (Sheet.HOLDINGS, f"{Hold.PRICE}5"),
    (Sheet.HOLDINGS_VIEW, f"F{layout.HV_HELD.first_row}"),
]  # fmt: skip


@pytest.fixture(scope="module", params=[("ko", "USD"), ("en", "EUR"), ("ko", "KRW")],
                ids=lambda b: "-".join(b))  # fmt: skip
def built(request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory
          ) -> tuple[Built, str]:  # fmt: skip
    lang, base = request.param
    path: Path = tmp_path_factory.mktemp("rates") / f"{lang}-{base}.xlsx"
    build_workbook(lang=lang, base=base).save(path)
    return Built(load_workbook(path), lang), base


@pytest.mark.parametrize(("which", "at"), RATE_CELLS)
def test_every_rate_cell_shows_a_rate_below_1(
    built: tuple[Built, str], which: Sheet, at: str
) -> None:
    wb, base = built
    fmt = wb.format(which, at)
    if base == "KRW":
        assert fmt in ("#,##0.00", '#,##0.00;-#,##0.00;"-"')
    else:
        assert fmt in (SMALL, SMALL_OR_DASH)


def test_the_dashboard_sentence_shows_a_small_average_and_rate(built: tuple[Built, str]) -> None:
    wb, base = built
    with language(wb.lang):
        sentence = str(wb.wb[sheet_name(Sheet.DASHBOARD)]["D18"].value)
    assert sentence.count(f'"{SMALL_RATE}"') == (0 if base == "KRW" else 2)
