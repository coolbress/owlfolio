"""A rate is shown in the direction that is 1 or more, with both codes; the won and the
yen per 100 JPY (#47).

Seams: `money.shown_rate`, the rule in Python, and `money.rate_way`, the same rule as
formula text, read for its branches. How Google Sheets calculates it is seen there only.
"""

from __future__ import annotations

import pytest

from owlfolio.money import base_currency, rate_sentence, rate_way, shown_rate
from owlfolio.sheet.refs import joined


@pytest.mark.parametrize(
    ("base", "code", "rate", "shown"),
    [
        ("KRW", "USD", 1400, (1, "USD", 1400, "KRW")),  # 1 USD = 1,400.00 KRW
        ("USD", "KRW", 1 / 1400, (1, "USD", 1400, "KRW")),  # the same, in a dollar build
        ("KRW", "JPY", 9.3, (100, "JPY", 930, "KRW")),  # per 100 JPY
        ("JPY", "KRW", 1 / 9.3, (100, "JPY", 930, "KRW")),  # per 100 JPY in a yen build
        ("USD", "EUR", 1.08, (1, "EUR", 1.08, "USD")),
        ("EUR", "USD", 1 / 1.08, (1, "EUR", 1.08, "USD")),
        ("USD", "JPY", 1 / 150, (1, "USD", 150, "JPY")),
        ("KRW", "KRW", 1, (1, "KRW", 1, "KRW")),  # the base's own row
    ],
)  # fmt: skip
def test_a_rate_is_shown_at_1_or_more_with_both_codes(
    base: str, code: str, rate: float, shown: tuple[int, str, float, str]
) -> None:
    n, left, value, right = shown_rate(code, base, rate)
    assert (n, left, right) == (shown[0], shown[1], shown[3])
    assert value == pytest.approx(shown[2])


def test_an_average_follows_the_direction_of_todays_rate() -> None:
    """Both sides of one currency read the same way, even if one crossed 1."""
    assert shown_rate("EUR", "USD", 0.98, by=1.08) == (1, "EUR", 0.98, "USD")
    assert shown_rate("EUR", "USD", 0.98, by=0) == pytest.approx((1, "USD", 1 / 0.98, "EUR"))


def test_no_rate_is_shown_as_it_is() -> None:
    assert shown_rate("XYZ", "KRW", 0) == (1, "XYZ", 0, "KRW")


@pytest.mark.parametrize("base", ["KRW", "USD", "JPY", "EUR"])
def test_the_formula_carries_the_same_branches(base: str) -> None:
    with base_currency(base):
        way = rate_way("c", "v", by="b")
    # No rate: all four parts are shown as they are, under one condition (#426).
    assert all(part.startswith("IF(N(v)<=0,") for part in way if part != "1")
    assert way.value.startswith("IF(N(v)<=0,v,")
    assert way.left.startswith("IF(N(v)<=0,c,")
    assert way.right.startswith(f'IF(N(v)<=0,"{base}",')
    assert way.n == "1" or way.n.startswith("IF(N(v)<=0,1,")
    assert "IF(N(b)>0,b,v)>=1" in way.value  # today's rate decides, else the value itself
    assert "1/v" in way.value
    per_100 = {"KRW": ('c="JPY"', "100*v"), "JPY": ('c="KRW"', "100/v")}.get(base)
    if per_100:
        assert per_100[0] in way.n
        assert per_100[1] in way.value
    else:
        assert way.n == "1"


def test_a_sentence_names_both_codes() -> None:
    with base_currency("USD"):
        sentence, way = rate_sentence("c", "v"), rate_way("c", "v")
    assert sentence == f'1&" "&{way.left}&" = "&TEXT({way.value},"#,##0.00")&" "&{way.right}'
    assert (way.left, way.right) == (
        'IF(N(v)<=0,c,IF(v>=1,c,"USD"))',
        'IF(N(v)<=0,"USD",IF(v>=1,"USD",c))',
    )


def test_words_with_places_become_one_formula() -> None:
    assert joined("{n} {a}당 {b}", n="X", a="Y", b="Z") == 'X&" "&Y&"당 "&Z'
    assert joined("Now · {b} per {n} {a}", n="X", a="Y", b="Z") == ('"Now · "&Z&" per "&X&" "&Y')
