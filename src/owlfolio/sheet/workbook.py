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
    dashboard,
    dividends,
    guide,
    holdings,
    holdings_view,
    inputs,
    lists,
    performance,
    rebalance,
    settings,
    trades,
)  # fmt: skip

#: Each sheet's module. Each writes only its own sheet, so the order does not
#: matter; this is the old builder's. `settings` still writes on the input sheet,
#: after `inputs` (#47's piece 7e moves it to a sheet of its own).
SHEETS: tuple[Callable[[Build], None], ...] = (
    inputs.build, settings.build, trades.build, holdings.build, currencies.build, lists.build,
    dashboard.build, dividends.build, rebalance.build, performance.build,
    holdings_view.build, currency_view.build, guide.build, check.build,
    contract.build,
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
