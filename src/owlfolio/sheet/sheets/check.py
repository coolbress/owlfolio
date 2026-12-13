"""The check sheet ("검증"), in the two example builds only.

It sets the values `owlfolio.reference` computes for the build's example trades beside
the values the sheet's formulas give, and says whether each pair matches. Only
quantities the trades alone decide are compared, nothing that depends on
today's prices or rates. Once imported, the line under the title should read
that every item matches.
"""

from __future__ import annotations

from openpyxl.styles import Border

from ... import reference
from ...trades import Kind, Trade
from .. import layout, style
from ..context import Build
from ..labels import CHECK, CHECK_HEADS, Sheet, sheet_name
from ..layout import Cur, Hold, Tx
from ..refs import down, sheet
from ..style import ACCENT
from .holdings_view import account_quantity

t = CHECK
FIRST = 5
NUMBER = "#,##0.00"


def _fixed(trades: tuple[Trade, ...], base: str) -> list[tuple[str, float, str]]:
    """`_items` the trades alone decide: the model is run at two sets of past rates far apart,
    and an item they give differently depends on Google's past rates (a sale's proceeds, a
    dividend, a buy's shortfall, #50), so it is left out (decided 2026-12-13). Each currency
    and each day takes its own rates, so that two shares of one total cannot cancel."""
    foreign = sorted({reference.currency_of(t, base) or base for t in trades} - {base})
    days = sorted({t.day for t in trades})
    low, high = (
        _items(trades, base, {cur: {day: (i + 2) * step + n * step**2
                                    for n, day in enumerate(days)}
                              for i, cur in enumerate(foreign)})
        for step in (1, 3)
    )  # fmt: skip
    return [item for item, other in zip(low, high, strict=True) if abs(item[1] - other[1]) < 1e-6]


def _items(trades: tuple[Trade, ...], base: str,
           dated: reference.DatedRates) -> list[tuple[str, float, str]]:  # fmt: skip
    """(label, the reference model's value in `base` at the past rates `dated`, the sheet's
    formula), in the old order."""
    tc, hc = layout.trades, layout.holdings
    cur_sheet = sheet(sheet_name(Sheet.CURRENCIES))
    missing = t["missing"]

    def held(code: str, col: str) -> str:
        return f'=IFERROR(INDEX({hc(col)},MATCH("{code}",{hc(Hold.CODE)},0)),"{missing}")'

    def per_currency(cur: str, col: str) -> str:
        rows = down(col, layout.CURRENCY_FIRST_ROW, cur_sheet)
        codes = down(Cur.CODE, layout.CURRENCY_FIRST_ROW, cur_sheet)
        return f'=IFERROR(INDEX({rows},MATCH("{cur}",{codes},0)),"{missing}")'

    out = reference.calculate(trades, base, dated=dated)
    totals = out.totals
    items: list[tuple[str, float, str]] = [
        (t["net_in"], totals.net_in, f"={layout.NET_IN.ref()}"),
        (t["realized"], totals.realized, f"=SUM({tc(Tx.REALIZED_KRW)})"),
        (t["income"], totals.income, f"=SUM({tc(Tx.INCOME_KRW)})"),
        (t["tax"], totals.tax, f"=SUM({tc(Tx.TAX)})"),
        (t["fx_gain"], totals.fx_gain, f"=SUM({tc(Tx.FX_GAIN)})"),
    ]
    for cur in sorted(out.cash):
        items.append((t["cash"].format(cur=cur), out.cash[cur], per_currency(cur, Cur.CASH)))
    for cur, pool in sorted(out.pools.items()):
        if cur != base:
            # With the cost carried in by exchanges between foreign currencies (#49).
            formula = (f'=SUMIFS({tc(Tx.FX_COST_CHANGE)},{tc(Tx.CUR)},"{cur}")'
                       f'+SUMIFS({tc(Tx.FX2_ADD)},{tc(Tx.CUR2)},"{cur}")')  # fmt: skip
            items.append((t["fx_cost"].format(cur=cur), pool.basis_krw, formula))
    for code, position in out.positions.items():
        items += [
            (t["qty"].format(code=code), position.quantity, held(code, Hold.QTY)),
            (t["cost"].format(code=code), position.cost, held(code, Hold.COST)),
            (t["cost_krw"].format(code=code), position.cost_krw, held(code, Hold.COST_KRW)),
        ]
    return items + _transferred(trades, out)


def _transferred(trades: tuple[Trade, ...],
                 out: reference.Result) -> list[tuple[str, float, str]]:  # fmt: skip
    """What transfers of shares moved (#75): no total shows it, so each account named is
    compared by what it holds, and the cost that went along. None without such a row."""
    rows = reference.one_name_per_account(trades)  # as `out.accounts` is keyed
    moves = [x for x in rows if x.kind is Kind.TRANSFER and x.code and x.to_account]
    if not moves:
        return []
    named = dict.fromkeys((name, reference.normal_code(x.code) or "")
                          for x in moves for name in (x.account, x.to_account or ""))  # fmt: skip
    items: list[tuple[str, float, str]] = []
    for account, code in named:
        quantity = out.accounts.get(account, reference.Account()).quantity.get(code, 0)
        formula = "=" + account_quantity(f'"{code}"', f'"{account}"')
        items.append((t["account_qty"].format(account=account, code=code), quantity, formula))
    tc = layout.trades
    moved = f'=SUMIFS({tc(Tx.MOVED_KRW)},{tc(Tx.CODE)},"?*")'
    return [*items, (t["moved_cost"], out.moved_cost, moved)]


def build(ctx: Build) -> None:
    if not ctx.sample:
        return
    ws = ctx[Sheet.CHECK]
    items = _fixed(ctx.example.trades, ctx.base)  # in their written order, whatever the shuffle
    style.paint(ws, max(40, FIRST + len(items)), 8)  # the ground reaches past the last item
    style.title(ws, t["title"], t["sub"])
    style.header(ws, 4, 1, CHECK_HEADS)
    ws.freeze_panes = f"A{FIRST}"  # the heading stays over the items (#302)
    match, differ = t["match"], t["differ"]
    for i, (label, expected, formula) in enumerate(items):
        r = FIRST + i
        style.put(ws, f"A{r}", label)
        style.put(ws, f"B{r}", round(expected, 4), NUMBER)
        style.put(ws, f"C{r}", formula, NUMBER)
        verdict = f'=IF(ISNUMBER(C{r}),IF(ABS(B{r}-C{r})<0.5,"{match}","{differ}"),"{differ}")'
        style.put(ws, f"D{r}", verdict, align="center", bold=True)
    last, n = FIRST + len(items) - 1, len(items)
    verdicts = f"D{FIRST}:D{last}"
    summary = (f'=IF(COUNTIF({verdicts},"{match}")={n},"{t["all_match"].format(n=n)}",'
               f'"{t["some_differ"]}"&COUNTIF({verdicts},"{differ}")&"{t["count"]}")')  # fmt: skip
    style.put(ws, "A2", summary, kind="plain", bold=True, color=ACCENT, border=Border())
    rule = style.cell_is("equal", f'"{differ}"', style.warn_font(), style.fill(style.WARN))
    ws.conditional_formatting.add(verdicts, rule)
    style.widths(ws, [34, 20, 20, 10])
