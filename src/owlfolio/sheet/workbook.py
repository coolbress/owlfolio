"""The whole template: every sheet module, then the finalize step."""

from __future__ import annotations

from collections.abc import Callable

from openpyxl import Workbook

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
    history,
    holdings,
    holdings_view,
    inputs,
    lists,
    performance,
    rebalance,
    trades,
)  # fmt: skip

#: Each sheet's module. Each writes only its own sheet, so the order does not
#: matter; this is the old builder's.
SHEETS: tuple[Callable[[Build], None], ...] = (
    inputs.build, history.build, trades.build, holdings.build, currencies.build, lists.build,
    dashboard.build, dividends.build, rebalance.build, performance.build,
    holdings_view.build, currency_view.build, guide.build, check.build,
    contract.build,
)  # fmt: skip


def build_workbook(
    *, lang: str, sample: bool = False, shuffle: int | None = None, edge: bool = False
) -> Workbook:
    """The blank template in `lang` ("ko" or "en"), or with `sample` the example trades
    and the check sheet.

    With `shuffle`, the example trades are written in an order shuffled with
    that seed. With `edge`, the second sample's trades and its check sheet.
    """
    with language(lang):
        ctx = new_build(sample=sample, shuffle=shuffle, edge=edge)
        for build in SHEETS:
            build(ctx)
        finalize(ctx)
    return ctx.wb
