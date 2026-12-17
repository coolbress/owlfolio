"""The whole template: every sheet module, then the finalize step."""

from __future__ import annotations

from collections.abc import Callable

from openpyxl import Workbook

from ..money import base_currency
from .context import Build, new_build
from .finalize import finalize
from .labels import language
from .sheets import (
    check,
    contract,
    currencies,
    currency_view,
    daily_assets,
    dashboard,
    dividends,
    guide,
    holdings,
    holdings_view,
    inputs,
    lists,
    past_closes,
    past_rates,
    performance,
    rebalance,
    settings,
    trades,
    weekly_assets,
    weekly_bench,
)  # fmt: skip

#: Each sheet's module, in the old builder's order. Each writes only its own sheet,
#: so the order does not matter, save one: `settings` still writes ② and ③ on the
#: input sheet and runs after `inputs` (#47's piece 7e moves them to their own sheet).
SHEETS: tuple[Callable[[Build], None], ...] = (
    inputs.build, settings.build, trades.build, holdings.build, currencies.build, lists.build,
    dashboard.build, dividends.build, rebalance.build, performance.build,
    holdings_view.build, currency_view.build, guide.build, check.build,
    contract.build, past_rates.build, past_closes.build, daily_assets.build,
    weekly_assets.build, weekly_bench.build,
)  # fmt: skip


def build_workbook(
    *,
    lang: str,
    sample: bool = False,
    shuffle: int | None = None,
    edge: bool = False,
    base: str = "KRW",
) -> Workbook:
    """The blank template in `lang` ("ko" or "en"), or with `sample` the example trades
    and the check sheet, with every total in the base currency `base` (`money.BASES`).

    `base` has a default here, the won the template was first built for, so that a
    test need not name it; the command line will have none (#38).

    With `shuffle`, the example trades are written in an order shuffled with
    that seed. With `edge`, the second sample's trades and its check sheet.
    """
    with language(lang), base_currency(base):
        ctx = new_build(sample=sample, shuffle=shuffle, edge=edge, base=base)
        for build in SHEETS:
            build(ctx)
        finalize(ctx)
    return ctx.wb
