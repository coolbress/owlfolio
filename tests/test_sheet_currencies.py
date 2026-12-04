"""The currency calculation sheet ("통화 계산") equals the old builder's, blank and sample."""

from __future__ import annotations

from pathlib import Path

import pytest

from old_build import KINDS, built_digest, stored_digest
from owlfolio.sheet import layout
from owlfolio.sheet.context import new_build
from owlfolio.sheet.labels import CURRENCY_VIEW, DASHBOARD, Sheet
from owlfolio.sheet.layout import Cur, Tx
from owlfolio.sheet.sheets import currencies, currency_view, dashboard


@pytest.mark.parametrize("kind", KINDS)
def test_currency_sheet_equals_the_old_build(kind: str, tmp_path: Path) -> None:
    built = built_digest(currencies.build, Sheet.CURRENCIES, kind, tmp_path)
    assert built == stored_digest(Sheet.CURRENCIES, kind)


R = layout.CURRENCY_FIRST_ROW + 1


def _cell(col: str) -> str:
    ctx = new_build(sample=False)
    currencies.build(ctx)
    return str(ctx[Sheet.CURRENCIES][f"{col}{R}"].value)


def test_todays_rate_falls_back_from_google_to_the_dollar_to_the_last_exchange() -> None:
    """#47: Google's pair, the pair through the dollar, the app's saved rate, then the
    latest exchange's own rate; 0 when there is none (the dashboard warns of it)."""
    rate = _cell(Cur.RATE)
    order = [f"ISNUMBER(${layout.CURRENCY_LIVE}{R})", f"ISNUMBER(${Cur.VIA_USD}{R})",
             f"ISNUMBER(${Cur.SAVED}{R})", f"ISNUMBER(${Cur.TRADE_RATE}{R})"]  # fmt: skip
    assert [rate.index(x) for x in order] == sorted(rate.index(x) for x in order)
    assert rate.endswith(f"${Cur.TRADE_RATE}{R},0)))))))")
    assert '"CURRENCY:"&$A6&"USD")*GOOGLEFINANCE("CURRENCY:"&"USD"&' in _cell(Cur.VIA_USD)


def test_the_last_exchange_rate_is_its_amount_over_its_quantity_not_the_rate_column() -> None:
    """The trade calculation's rate column reads today's rate: reading it here would make
    today's rate read itself. The latest is the largest order key: the later date, then
    the lower row."""
    own = _cell(Cur.TRADE_RATE)
    assert layout.trades(Tx.RATE) not in own
    for col in (Tx.ORDER, Tx.AMOUNT, Tx.QTY):
        assert layout.trades(col) in own
    amount = layout.trades(Tx.AMOUNT)  # an exchange with no amount would give a rate of 0
    assert f'"fx_buy",{amount},">0"),MAXIFS(' in own
    assert f'"fx_sell",{amount},">0")),IF(o=0,"",' in own


def test_the_exchange_date_shows_only_when_its_rate_is_used() -> None:
    day = _cell(Cur.TRADE_DAY)
    assert day.startswith(f'=IF(OR($A{R}="",')
    assert f"ISNUMBER(${Cur.VIA_USD}{R}),AND(" in day
    assert f'NOT(ISNUMBER(${Cur.TRADE_RATE}{R}))),"",' in day
    assert layout.trades(Tx.DAY) in day


def test_the_dashboard_and_the_currency_view_name_the_exchange_used() -> None:
    """#47: "GBP 환율을 못 가져와 2023-05-02 환전의 환율로 계산합니다."; the currency
    view's three-month chart, which Google cannot draw for it, shows the date instead."""
    ctx = new_build(sample=False)
    dashboard.build(ctx)
    currency_view.build(ctx)
    warning = str(ctx[Sheet.DASHBOARD][layout.WARNING.a1].value)
    assert f'"{DASHBOARD["trade_rate_mid"]}"&TEXT(' in warning
    assert f'"yyyy-mm-dd")&"{DASHBOARD["trade_rate_end"]}",' in warning
    chart = str(ctx[Sheet.CURRENCY_VIEW][f"E{layout.CV_TREND_FIRST}"].value)
    assert chart.endswith(f'"yyyy-mm-dd")&"{CURRENCY_VIEW["trade_rate"]}"))')
