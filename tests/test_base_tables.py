"""The tables that hold the base currencies stay in step (#425): a new base added to
`money.BASES` and left out of a table that needs every base fails here, not in a build.

Seam: the tables themselves. A table meant to hold only some bases says so below.
"""

from __future__ import annotations

from owlfolio.markets import BASE_INDEXES
from owlfolio.money import BASES, DECIMALS, WHOLE_RATES
from owlfolio.sheet.labels import BASE_NAMES


def test_a_table_that_needs_every_base_has_each_one_in_the_order_of_bases() -> None:
    for name, table in (("DECIMALS", DECIMALS), ("BASE_NAMES", BASE_NAMES)):
        assert tuple(table) == BASES, name


def test_the_indexes_of_a_market_have_a_key_for_every_base() -> None:
    # The order of the keys is not read; the indexes of a base are shown in their own order.
    assert set(BASE_INDEXES) == set(BASES)
    assert all(BASE_INDEXES[base] for base in BASES)


def test_the_bases_whose_rate_is_a_whole_number_are_some_of_the_bases() -> None:
    # `WHOLE_RATES` is meant to hold only some bases: KRW, whose rates are in the hundreds
    # or thousands of won, not every base.
    assert sorted(WHOLE_RATES) == ["KRW"]
    assert set(WHOLE_RATES) <= set(BASES)
    assert len(WHOLE_RATES) < len(BASES)
