"""A rate into the base reads in every base (#95): below 1 (1 KRW = 0.000757 USD) it
shows up to six decimals instead of `0.00`; in the won, where no listed currency is
worth less than one unit, every rate keeps the two decimals it had.

Seams: `money.shown` and `money.rate_text`, and the built workbook saved and read back
(number formats and formula text). How Google Sheets draws a conditional format is seen
there only.
"""

from __future__ import annotations

from dataclasses import dataclass

import pytest
from openpyxl import Workbook

from owlfolio.money import RATE_MARK, SMALL_RATE, WHOLE_RATES, base_currency, rate_text, shown
from owlfolio.sheet import layout
from owlfolio.sheet.labels import CURRENCIES, Sheet, language, sheet_name
from owlfolio.sheet.layout import Check, Cur, Hold, Set, Tx
from shared_builds import Builds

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
    """#47: a sentence's rate is 1 or more (`rate_way`), so it needs no small-rate format."""
    with base_currency("KRW"):
        assert rate_text("x") == 'TEXT(x,"#,##0.0")'
    with base_currency("USD"):
        assert rate_text("x") == 'TEXT(x,"#,##0.00")'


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
    (Sheet.CURRENCIES, f"{Cur.RATE}6"), (Sheet.CURRENCIES, f"{layout.CURRENCY_LIVE}6"),
    (Sheet.CURRENCIES, f"{Cur.AVG_BUY}5"), (Sheet.CURRENCIES, f"{Cur.NOW}5"),
    (Sheet.TRADES, f"{Tx.RATE}5"), (Sheet.HOLDINGS, f"{Hold.RATE}5"),
    # A typed price, and where it is shown again. The input sheet's Amount has its own format,
    # up to eight decimals for a corporate action's ratio (#75, `test_offering_corporate`).
    (Sheet.SETTINGS, f"{Set.MANUAL}{layout.TICKER_SETTINGS.first_row}"),
    (Sheet.HOLDINGS, f"{Hold.MANUAL}5"), (Sheet.HOLDINGS, f"{Hold.PRICE}5"),
    (Sheet.HOLDINGS_VIEW, f"F{layout.HV_HELD.first_row}"),
    # A price worked out from amounts takes the same rule (#47 piece 14, decided 2026-12-06):
    # a row's price per unit, and the average price beside today's on the holdings view.
    (Sheet.INPUT, f"{Check.UNIT}5"),
    (Sheet.HOLDINGS, f"{Hold.AVG}5"), (Sheet.HOLDINGS_VIEW, f"E{layout.HV_HELD.first_row}"),
]  # fmt: skip


@pytest.fixture(scope="module", params=[("ko", "USD"), ("en", "EUR"), ("ko", "KRW")],
                ids=lambda b: "-".join(b))  # fmt: skip
def built(request: pytest.FixtureRequest, builds: Builds) -> tuple[Built, str]:
    lang, base = request.param
    return Built(builds.read(lang, base=base), lang), base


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


def test_the_dashboard_sentence_shows_its_rates_at_1_or_more(built: tuple[Built, str]) -> None:
    """#47: the average and today's rate read the way today's rate is 1 or more, so no
    small-rate format is needed; one decimal in the won, two elsewhere."""
    wb, base = built
    with language(wb.lang):
        sentence = str(wb.wb[sheet_name(Sheet.DASHBOARD)]["D18"].value)
    assert f'"{SMALL_RATE}"' not in sentence
    assert "IF(N(now_rate)>0,now_rate,avg_rate)>=1" in sentence  # the average reads as today
    decimals = '"#,##0.0")' if base == "KRW" else '"#,##0.00")'
    assert sentence.count(decimals) == 2
