"""One day's trades in two orders, one for cash and one for holdings (#47 piece 11a, owner
2026-12-05; close to #71's rule 2 and #72's two keys).

Cash (each currency's balance, average rate and shortfall conversion) counts money coming
in first: deposit, dividend, interest, split, sell, buy currency, sell currency, buy,
withdrawal (a currency bought before one sold, owner 2026-12-05). Holdings (each code's
quantity, cost and realised gain) count a split, then buys, then sells. A row with an
Order number comes first, by its number; rows with the same number or none go by that
order, then by row. The five cases are the ones worked through before the owner chose
(#47's section of 2026-12-05), with their numbers; cases A to D are the currency cases
worked through for the second decision.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from itertools import permutations

import pytest

from owlfolio.reference import Result, calculate
from owlfolio.trades import Kind, Trade

D1, D2 = date(2026, 1, 5), date(2026, 1, 6)
DEPOSIT = Trade(D1, "a", Kind.DEPOSIT, amount=10_000_000)
#: 1,100 dollars at 1,300 won, 1,000 of them spent on A: 100 left before the day.
DOLLARS = Trade(D1, "a", Kind.FX_BUY, "USD", "KRW", quantity=1100, amount=1_430_000)
HOLD_A = Trade(D1, "a", Kind.BUY, "AAPL", "USD", quantity=10, amount=1000)
HOLD_X = Trade(D1, "a", Kind.BUY, "KRX:000001", quantity=10, amount=100_000)


def x(kind: Kind, qty: float, amount: float) -> Trade:
    return Trade(D2, "a", kind, "KRX:000001", quantity=qty, amount=amount)


def usd(kind: Kind, code: str, qty: float, amount: float) -> Trade:
    return Trade(D2, "a", kind, code, "USD" if kind is not Kind.FX_SELL else "KRW",
                 quantity=qty, amount=amount)  # fmt: skip


CASES = {
    "1 none held, buy 10 and sell 10": (
        [DEPOSIT], [x(Kind.BUY, 10, 100_000), x(Kind.SELL, 10, 120_000)]),
    "2 sell A to buy B, in dollars": (
        [DEPOSIT, DOLLARS, HOLD_A],
        [usd(Kind.SELL, "AAPL", 10, 1200), usd(Kind.BUY, "MSFT", 5, 1100)]),
    "3 hold 10, buy 10 and sell 10": (
        [DEPOSIT, HOLD_X], [x(Kind.BUY, 10, 140_000), x(Kind.SELL, 10, 150_000)]),
    "4 sell A, buy A back, buy B": (
        [DEPOSIT, DOLLARS, HOLD_A],
        [usd(Kind.SELL, "AAPL", 10, 1200), usd(Kind.BUY, "AAPL", 5, 500),
         usd(Kind.BUY, "MSFT", 5, 600)]),
    "5 sell A, buy A, sell the dollars": (
        [DEPOSIT, DOLLARS, HOLD_A],
        [usd(Kind.SELL, "AAPL", 10, 1200), usd(Kind.BUY, "AAPL", 1, 110),
         usd(Kind.FX_SELL, "USD", 1000, 1_380_000)]),
}  # fmt: skip

#: (quantity and base cost per code, realised gain, FX gain, cash per currency).
EXPECTED = {
    "1 none held, buy 10 and sell 10": (
        {"KRX:000001": (0, 0)}, 20_000, 0, {"KRW": 10_020_000}),
    "2 sell A to buy B, in dollars": (
        {"AAPL": (0, 0), "MSFT": (5, 1_430_000)}, 260_000, 0,
        {"KRW": 8_570_000, "USD": 200}),
    "3 hold 10, buy 10 and sell 10": (
        {"KRX:000001": (10, 120_000)}, 30_000, 0, {"KRW": 9_910_000}),
    "4 sell A, buy A back, buy B": (
        {"AAPL": (5, 650_000), "MSFT": (5, 780_000)}, 260_000, 0,
        {"KRW": 8_570_000, "USD": 200}),
    "5 sell A, buy A, sell the dollars": (
        {"AAPL": (1, 131_182)}, 248_182, 80_000, {"KRW": 9_950_000, "USD": 190}),
}  # fmt: skip


def summary(result: Result) -> tuple[dict[str, tuple[float, int]], int, int, dict[str, float]]:
    held = {code: (p.quantity, round(p.cost_krw)) for code, p in result.positions.items()}
    totals = result.totals
    cash = {cur: round(v, 6) for cur, v in result.cash.items()}
    return held, round(totals.realized), round(totals.fx_gain), cash


@pytest.mark.parametrize("name", list(CASES))
def test_each_case_gives_its_numbers_in_every_row_order(name: str) -> None:
    """The day's rows in every order give the numbers decided: rows typed or sorted
    differently change nothing."""
    before, day = CASES[name]
    for rows in permutations(day):
        assert summary(calculate([*before, *rows])) == EXPECTED[name], rows


def test_a_numbered_day_follows_its_numbers() -> None:
    """Sold first, then bought back: with Order numbers the sale is counted first, so the
    gain is the one that happened (10 held at 10,000 sold at 15,000, then 10 bought at
    14,000), not case 3's 30,000."""
    sell = Trade(D2, "a", Kind.SELL, "KRX:000001", quantity=10, amount=150_000, order=1)
    buy = Trade(D2, "a", Kind.BUY, "KRX:000001", quantity=10, amount=140_000, order=2)
    for rows in permutations([buy, sell]):
        held, realized, _, _ = summary(calculate([DEPOSIT, HOLD_X, *rows]))
        assert (held, realized) == ({"KRX:000001": (10, 140_000)}, 50_000)


def test_numbered_rows_come_before_the_others_of_their_day() -> None:
    """A numbered sale comes before an unnumbered buy of the same code, though buys come
    first in the holdings order."""
    sell = Trade(D2, "a", Kind.SELL, "KRX:000001", quantity=10, amount=150_000, order=1)
    buy = x(Kind.BUY, 10, 140_000)
    held, realized, _, _ = summary(calculate([DEPOSIT, HOLD_X, buy, sell]))
    assert (held, realized) == ({"KRX:000001": (10, 140_000)}, 50_000)


def ex(kind: Kind, cur: str, qty: float, amount: float, base: str = "KRW", day: date = D2,
       order: int | None = None) -> Trade:  # fmt: skip
    return Trade(day, "a", kind, cur, base, quantity=qty, amount=amount, order=order)


def pools(result: Result, base: str) -> tuple[dict[str, tuple[float, float]], float]:
    held = {c: (round(p.units, 6), round(p.basis_krw, 2)) for c, p in result.pools.items()
            if c != base}  # fmt: skip
    return held, round(result.totals.fx_gain, 2)


@pytest.mark.parametrize(
    ("base", "before", "day", "expected"),
    [
        # A: sell dollars for won, buy yen with the won.
        ("KRW", [ex(Kind.FX_BUY, "USD", 1000, 1_300_000, day=D1)],
         [ex(Kind.FX_SELL, "USD", 1000, 1_400_000), ex(Kind.FX_BUY, "JPY", 100_000, 900_000)],
         ({"USD": (0, 0), "JPY": (100_000, 900_000)}, 100_000)),
        # B: in a dollar base, sell won for dollars, buy yen with the dollars.
        ("USD", [ex(Kind.FX_BUY, "KRW", 1_300_000, 1000, "USD", D1)],
         [ex(Kind.FX_SELL, "KRW", 1_300_000, 1050, "USD"),
          ex(Kind.FX_BUY, "JPY", 150_000, 1000, "USD")],
         ({"KRW": (0, 0), "JPY": (150_000, 1000)}, 50)),
        # C: none held; buy 1,000 dollars and sell them the same day.
        ("KRW", [],
         [ex(Kind.FX_BUY, "USD", 1000, 1_300_000), ex(Kind.FX_SELL, "USD", 1000, 1_350_000)],
         ({"USD": (0, 0)}, 50_000)),
    ],
    ids=["A sell dollars, buy yen", "B base USD, sell won, buy yen", "C buy and sell dollars"],
)  # fmt: skip
def test_a_currency_bought_comes_before_one_sold_and_other_currencies_do_not_matter(
    base: str, before: list[Trade], day: list[Trade],
    expected: tuple[dict[str, tuple[float, float]], float],
) -> None:  # fmt: skip
    """The owner's second decision of 2026-12-05: in the cash order a Buy currency comes
    before a Sell currency. Exchanges of different currencies give the same result in any
    order, the base keeping no average (A, B); a currency bought and sold on one day books
    its gain that day (C)."""
    for rows in permutations(day):
        assert pools(calculate([*before, *rows], base), base) == expected, rows


def test_a_currency_sold_and_bought_back_on_one_day_mixes_the_average_unless_numbered() -> None:
    """Case D, the limit left: 1,000 dollars held at 1,300 are sold for 1,400,000 and 1,000
    bought back for 1,350,000. Counted buy first, the sale takes the average with the day's
    buy in it (gain 75,000); numbered sale first, the gain that happened (100,000). No red
    overdraw and no cost below zero either way (11a-3's grey note names the day)."""
    held = ex(Kind.FX_BUY, "USD", 1000, 1_300_000, day=D1)
    sell, buy = ex(Kind.FX_SELL, "USD", 1000, 1_400_000), ex(Kind.FX_BUY, "USD", 1000, 1_350_000)
    for rows in permutations([sell, buy]):
        assert pools(calculate([held, *rows]), "KRW") == ({"USD": (1000, 1_325_000)}, 75_000)
    numbered = [held, replace(sell, order=1), replace(buy, order=2)]
    assert pools(calculate(numbered), "KRW") == ({"USD": (1000, 1_350_000)}, 100_000)
