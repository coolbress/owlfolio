"""The dollar's example build (`owlfolio build --base USD --sample`, #47 piece 13b).

Base USD, holding won stocks, yen cash and US stocks, with one buy of a won stock made
with too few won (the integrated-margin case): its shortfall is converted from the
dollars, here with no past rates given, so at today's. Only quoted codes (decided
2026-12-05): no Tokyo stock, as Google gives none a quote (#136), so the yen is held as
cash. Each expected value is worked out by hand from the rows, with the sum beside it.
"""

from __future__ import annotations

import pytest
from openpyxl import Workbook

from owlfolio import sample
from owlfolio.reference import calculate
from owlfolio.sheet import layout
from owlfolio.sheet.lint import lint
from shared_builds import Builds

#: Two of today's rates (dollars per won, per yen), far apart: a value the trades alone
#: decide is the same under both.
TODAY = ({"KRW": 1 / 1400, "JPY": 1 / 150}, {"KRW": 1 / 1000, "JPY": 1 / 100})
LOW, HIGH = (calculate(sample.DOLLAR_TRADES, "USD", today) for today in TODAY)
#: The won held before the buy beyond them: 7,000,000 bought, 3,500,000 spent on
#: Samsung, 15,228 of dividend after tax.
WON_HELD = 7000000 - 3500000 + 15228
SHORT = 4000500 - WON_HELD  # the 000660 buy and its fee, less the won held: 485,272


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("net_in", 20000),
        # AAPL: 5 of 20 sold for 1,200 less 0.3, at a quarter of the 4,601 cost
        ("realized", 1199.7 - 4601 / 4),
        # After tax: Samsung's 18,000 less 2,772 won at the won's average 5,000 / 7,000,000,
        # SCHD's 10.2 less 1.53, and 12.4 of interest
        ("income", 15228 / 1400 + 8.67 + 12.4),
        ("tax", 2772 / 1400 + 1.53),
        # 100,000 of 300,000 yen bought for 2,000 dollars, sold for 680
        ("fx_gain", 680 - 2000 / 3),
    ],
)
def test_totals(name: str, expected: float) -> None:
    for result in (LOW, HIGH):
        assert getattr(result.totals, name) == pytest.approx(expected, abs=1e-6)


def test_cash() -> None:
    """The won end at zero: the buy beyond them converts the rest from the dollars."""
    for result, today in zip((LOW, HIGH), TODAY, strict=True):
        dollars = 20000 - 4601 - 5000 - 2000 - 1096.3 + 8.67 + 1199.7 + 680 + 12.4
        assert result.cash == pytest.approx(
            {"USD": dollars - SHORT * today["KRW"], "KRW": 0, "JPY": 200000}, abs=1e-6
        )


def test_foreign_pool_costs() -> None:
    for result in (LOW, HIGH):
        costs = {cur: pool.basis_krw for cur, pool in result.pools.items() if cur != "USD"}
        assert costs == pytest.approx({"KRW": 0, "JPY": 2000 * 2 / 3}, abs=1e-6)


# (code, quantity, cost in its currency, cost in dollars, or None where today's rate
# decides it)
POSITIONS = [
    ("NASDAQ:AAPL", 15, 4601 * 3 / 4, 4601 * 3 / 4),
    ("KRX:005930", 50, 3500000, 2500),  # at the won's average 5,000 / 7,000,000
    ("NYSEARCA:SCHD", 40, 1096.3, 1096.3),
    # The won held at their average, and the shortfall at today's rate
    ("KRX:000660", 20, 4000500, None),
]


def test_positions() -> None:
    assert list(LOW.positions) == [code for code, *_ in POSITIONS]
    for code, quantity, cost, in_dollars in POSITIONS:
        low, high = LOW.positions[code], HIGH.positions[code]
        assert (low.quantity, low.cost) == pytest.approx((quantity, cost), abs=1e-6), code
        if in_dollars is not None:
            assert low.cost_krw == pytest.approx(in_dollars, abs=1e-6), code
            assert high.cost_krw == pytest.approx(in_dollars, abs=1e-6), code
    # The won held carry their cost: 2,500 of the 5,000 left after Samsung, and the
    # dividend's 15,228 at the average 1,400; the shortfall comes at today's rate.
    for result, today in zip((LOW, HIGH), TODAY, strict=True):
        assert result.positions["KRX:000660"].cost_krw == pytest.approx(
            2500 + 15228 / 1400 + SHORT * today["KRW"], abs=1e-6
        )


@pytest.fixture(scope="module")
def built(builds: Builds) -> Workbook:
    return builds.book("ko", base="USD", sample=True)


#: The check sheet's rows from row 5. Left out, as they depend on Google's past rates: the
#: dollars held and KRX:000660's cost in dollars (the shortfall), and the won dividend's
#: worth and tax.
CHECKED = [
    ("넣은 돈 (달러)", 20000), ("실현손익 합계 (달러)", 1199.7 - 4601 / 4),
    ("실현 환차손익 합계 (달러)", 680 - 2000 / 3),
    ("현금 JPY", 200000), ("현금 KRW", 0),
    ("외화 현금 원가 JPY (달러)", 4000 / 3), ("외화 현금 원가 KRW (달러)", 0),
    ("NASDAQ:AAPL 수량", 15), ("NASDAQ:AAPL 원가", 3450.75),
    ("NASDAQ:AAPL 원가 (달러)", 3450.75),
    ("KRX:005930 수량", 50), ("KRX:005930 원가", 3500000), ("KRX:005930 원가 (달러)", 2500),
    ("NYSEARCA:SCHD 수량", 40), ("NYSEARCA:SCHD 원가", 1096.3),
    ("NYSEARCA:SCHD 원가 (달러)", 1096.3),
    ("KRX:000660 수량", 20), ("KRX:000660 원가", 4000500),
]  # fmt: skip


def test_the_check_sheet_leaves_out_only_what_past_rates_decide(built: Workbook) -> None:
    """What should happen: once imported, the check sheet says every item matches; the
    four values Google's past rates move are not compared (#50, decided 2026-12-13)."""
    ws = built["검증"]
    last = 4 + len(CHECKED)
    assert [ws[f"A{r}"].value for r in range(5, last + 1)] == [label for label, _ in CHECKED]
    written = [ws[f"B{r}"].value for r in range(5, last + 1)]
    assert written == pytest.approx([value for _, value in CHECKED], abs=1e-4)
    assert ws[f"A{last + 1}"].value is None
    assert ',"모두 일치 (18개)",' in str(ws["A2"].value)


def test_its_goal_and_contribution_are_in_dollars(built: Workbook) -> None:
    ws = built["설정"]
    assert (ws[layout.GOAL.a1].value, ws[layout.CONTRIBUTION.a1].value) == (40000, 1000)


def test_the_english_build_checks_the_same_values(builds: Builds) -> None:
    def worked(lang: str, sheet: str) -> list[object]:
        ws = builds.book(lang, base="USD", sample=True)[sheet]
        return [r[1].value for r in ws.iter_rows(min_row=5) if r[0].value]

    assert worked("en", "Check") == worked("ko", "검증")


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_the_lint_finds_nothing_in_the_dollar_sample(lang: str, builds: Builds) -> None:
    assert [str(p) for p in lint(builds.book(lang, base="USD", sample=True))] == []
