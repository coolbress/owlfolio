"""The hidden contract sheet: what the phone app reads and writes, by name (#37).

Each value or block the app reads is mirrored here, in a fixed place, by a plain
reference to its sheet, and named; each range the app writes, and the trade rows'
check beside `owl_trades` (#153), is named where it is. The names are English and the
same in every build, so the app depends on neither a sheet's name, its language nor a
cell address. A version number, the build's language and its base currency sit in named
cells of their own. When the version goes up: docs/builder/app-contract.md.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, Literal

from openpyxl.utils import get_column_letter
from openpyxl.workbook.defined_name import DefinedName

from .. import layout
from ..context import Build
from ..labels import Sheet, english
from ..layout import Area, Cell
from .holding_columns import described

#: 2: #38 removed the dollar's names; amounts are in the base. 3: #47 put two hidden columns
#: in the trade rows (order, ID), moving every column after the date and every input-sheet
#: position to the right of the trades. 4: #47 made a buy's and a sale's amount its total
#: before fees, where it was the price per share. 5: #47 put an exchange's currency in its
#: code and the money paid or received in its amount, where they held the currency and rate.
#: 6: #47 made the trade rate column the empty To account column (#75), read by nothing.
#: 7: #47 removed owl_manual_fx: no rate is typed; today's rate comes from Google, Google
#: through the dollar, the app's saved rate or the latest exchange.
#: 8: #47 moved owl_ticker_settings, owl_goal and owl_contribution to the settings sheet.
CONTRACT_VERSION: Final = 8
VERSION_NAME, LANGUAGE_NAME = "owl_contract_version", "owl_language"
BASE_NAME: Final = "owl_base_currency"


@dataclass(frozen=True)
class Entry:
    """One name: the cell or block it stands for, whether the app reads or writes it, and
    what it holds."""

    name: str
    source: Cell | Area
    app: Literal["read", "write"]
    about: str
    #: False for a read named where it is, not on the contract sheet, so that it covers
    #: the rows of the block beside it.
    mirrored: bool = True

    @property
    def shape(self) -> tuple[int, int]:
        """Rows and columns."""
        return (1, 1) if isinstance(self.source, Cell) else (self.source.rows, self.source.cols)


def _verdict(i: int, key: str) -> Entry:
    codes = layout.SIGNAL_CODES
    return Entry(f"owl_verdict_{key}", Cell(codes.on, codes.first_col, codes.first_row + i),
                 "read", f"the dashboard's {key} verdict: 1 warn, 2 note, 3 good; "
                 "empty when there is nothing to judge")  # fmt: skip


# fmt: off
ENTRIES: Final[tuple[Entry, ...]] = (
    Entry("owl_total_assets", layout.TOTAL, "read", "total assets in the base currency"),
    Entry("owl_net_deposits", layout.NET_IN, "read",
          "money put in less money taken out, in the base currency"),
    Entry("owl_total_gain", layout.MADE, "read",
          "what was made: total assets less money put in, in the base currency; 0 without "
          "trades"),
    Entry("owl_track_cash", layout.TRACK_CASH, "read",
          '"yes" when the trades track cash (a deposit or an exchange out of the base), else "no"'),
    Entry("owl_xirr", layout.XIRR, "read",
          "money-weighted yearly return; under a year since the first cash flow, the plain "
          "return since then, not annualized; empty without trades"),
    Entry("owl_sp500", layout.SP500, "read", "the S&P 500's change since the first trade day"),
    Entry("owl_kospi", layout.KOSPI, "read", "the KOSPI's change since the first trade day"),
    Entry("owl_benchmark_change", layout.BENCH_CHANGE, "read",
          "the change since the first trade day of the index the person chose for the same "
          "period, the number the performance sheet shows: in the base currency, or in the "
          "index's own currency when the pair gives no past rate; empty without trades"),
    Entry("owl_benchmark_name", layout.BENCH_NAME, "read",
          "the name of the index chosen for the same period, or the ticker typed"),
    Entry("owl_from_peak", layout.FROM_PEAK, "read",
          "how far assets, deposits and withdrawals left out, are below their highest of the "
          "last five years; 0 at it, empty without trades"),
    Entry("owl_first_day", layout.FIRST_DAY, "read",
          "the first counted trade's day; a row left out of the totals does not set it; "
          "empty without counted trades"),
    Entry("owl_twr", layout.TWR, "read",
          "time-weighted return over the last five years; empty without trades"),
    Entry("owl_max_drawdown", layout.MAX_DRAWDOWN, "read",
          "the largest such fall of the last five years; empty without trades"),
    Entry("owl_div_ytd", layout.DIV_YTD, "read",
          "dividends and interest this year, in the base currency"),
    Entry("owl_div_ttm", layout.DIV_TTM, "read",
          "dividends and interest, last 12 months, in the base currency"),
    # Every warning in full, as the line held before it showed the first and a count (#300);
    # the words stay those `app/contract.json` copies.
    Entry("owl_warning", layout.WARNING_FULL, "read",
          "the dashboard's warning line; empty when none"),
    Entry("owl_signals", layout.SIGNALS, "read",
          "six rows: the verdict's label, its code (1 warn, 2 note, 3 good), its sentence"),
    *(_verdict(i, key) for i, key in enumerate(layout.SIGNAL_KEYS)),
    Entry("owl_parts", layout.PARTS, "read",
          "four rows: where the gain came from (label, then its amount in the base currency in "
          "the third column)"),
    Entry("owl_holdings", layout.HOLDING_READ, "read",
          "the holdings calculation, one code per row, columns A to AL of that sheet; "
          "`columns` says what each holds, in what unit, and whether it can be empty"),
    Entry("owl_holding_no_quote", layout.HOLDING_NO_QUOTE, "read",
          "one cell per owl_holdings row, in its order: 1 on a code held now, of known "
          "currency, valued at 0 because no price could be had (no typed price, no quote, no "
          "saved price); empty on every other row"),
    Entry("owl_currencies", layout.CURRENCY_READ, "read",
          "one currency per row, the base first: code, stock, cash, sum, rate into the base, "
          "value in the base, (empty), share"),
    Entry("owl_currency_live", layout.LIVE_RATES, "read",
          "each currency row's live rate, beside owl_currencies' rows"),
    Entry("owl_months", layout.MONTHS, "read",
          "the last 12 months: month, money put in, realised gain, income"),
    Entry("owl_kinds", layout.KIND_LIST, "read", "the trade types, in the build's language"),
    Entry("owl_accounts", layout.ACCOUNT_LIST, "read", "the accounts the entry form offers"),
    Entry("owl_currency_list", layout.CURRENCY_LIST, "read", "the currencies the form offers"),
    Entry("owl_trades", layout.TRADE_COLS, "write",
          "the trade rows: day, order (hidden; empty, or a whole number 1 to 99 that orders one "
          "day's rows), account, ID (hidden text: empty, or `t` and 8 upper-case Crockford base32 "
          "characters, read without regard to case; the app writes it and no calculation "
          "reads it), type, code "
          "(an exchange's: the currency bought or sold), currency (of the money), quantity, "
          "amount (a buy's or a sale's total before fees; an exchange's money paid or "
          "received), fee, to account (a transfer's receiving account), memo"),
    Entry("owl_trade_checks", layout.TRADE_CHECKS, "read",
          "one message per trade row, in owl_trades' order, in the build's language: the row's "
          "first problem or note; empty for a row with no problem or an empty row", False),
    Entry("owl_trade_check_levels", layout.TRADE_CHECK_LEVELS, "read",
          "one code per trade row, in owl_trades' order: 1 problem, 2 note, empty with no "
          "message", False),
    Entry("owl_ticker_settings", layout.TICKER_SETTINGS, "write",
          "one code per row: code, name, asset class, target weight, manual price"),
    Entry("owl_manual_price_dates", layout.TICKER_PRICE_DATES, "write",
          "one day per owl_ticker_settings row, in its order: the day the row's manual price "
          "was typed, or empty; the daily history of total assets uses the price from that day "
          "on, and not at all when empty; the current total does not read the day"),
    Entry("owl_goal", layout.GOAL, "write", "the target assets, in the base currency"),
    Entry("owl_contribution", layout.CONTRIBUTION, "write",
          "the next amount to put in, in the base currency"),
    Entry("owl_save_rates", layout.SAVE_RATES, "write",
          "true when the app writes Google's last exchange rates into this sheet, false when "
          "not; a sheet without it counts as true"),
    Entry("owl_saved_prices", layout.HOLDING_SAVED, "write",
          "beside each holdings row: the saved price, the day saved, the code"),
    Entry("owl_saved_rates", layout.CURRENCY_SAVED, "write",
          "beside each currency row: the saved rate into the base, the currency"),
    Entry("owl_saved_rate_dates", layout.CURRENCY_SAVED_DAYS, "write",
          "one day per owl_saved_rates row, in its order: the day the row's rate was saved, "
          "or empty"),
    Entry("owl_asset_record", layout.RECORD, "write",
          "one day per row: day, total assets, net deposits; no calculation reads it"),
    # Home's small values (#493), added last so that no earlier name's mirror moves.
    Entry("owl_return_rate", layout.RETURN_RATE, "read",
          "total gain over net deposits (owl_total_gain over owl_net_deposits); empty when net "
          "deposits are 0 or less"),
    Entry("owl_class_shares", layout.CLASS_SHARES, "read",
          "eight rows, largest first: an asset class held, or cash, and its share of total "
          "assets; unused rows are empty; classes beyond eight are not listed"),
    Entry("owl_today_change", layout.TODAY_CHANGE, "read",
          "today's change of all holdings in the base currency (the sum of owl_holdings' "
          "column W)"),
    Entry("owl_today_change_rate", layout.TODAY_CHANGE_RATE, "read",
          "owl_today_change over the stocks' value a day ago (cash left out, as the dashboard's "
          "stock line has it); empty when there is no quote or no stock value"),
    Entry("owl_signal_short", layout.SIGNAL_SHORT, "read",
          "six rows, in owl_signals' order: one short line for each watch signal, under 30 "
          "characters, in the build's language"),
    Entry("owl_parts_share", layout.PARTS_SHARE, "read",
          "four rows, in owl_parts' order: that part's amount over owl_total_gain; empty "
          "when the total gain is 0 or less"),
    # The weekly series (#494), added last too.
    Entry("owl_weekly", layout.WEEKLY_ASSETS, "read",
          "one row a week of the daily assets, oldest first, 262 rows: the week's last day (a "
          "Sunday; the last row is today, whatever its day), total assets and net deposits on "
          "that day, in the base currency; rows past the history are empty, and every row is "
          "empty without trades"),
    # The weekly benchmark (#495), added last too.
    Entry("owl_weekly_benchmark", layout.WEEKLY_BENCHMARK, "read",
          "the chosen benchmark on the rows of owl_weekly, 262 rows: its close on the week's "
          "last day or the last close before it (the start's own when the week ends before the "
          "first close), in the index's own currency; its return and "
          "the time-weighted return, both since the later of the first trade day and five years "
          "ago, the benchmark's in the base currency when the pair gives a past rate; the "
          "benchmark's two columns are empty when Google gives no closes; every cell is empty "
          "without trades"),
    Entry("owl_benchmark_change_5y", layout.BENCH_CHANGE_5Y, "read",
          "the chosen benchmark's change over the period of owl_twr (since the later of the "
          "first trade day and five years ago), as the last row of owl_weekly_benchmark has "
          "it; owl_benchmark_change stays since the first trade day"),
    # The statistics of the weekly series (#496), added last too.
    Entry("owl_stats_portfolio", layout.STATS_PORTFOLIO, "read",
          "seven statistics of the portfolio's weekly series, top to bottom: CAGR, maximum "
          "drawdown, current drawdown, volatility (weekly, times the square root of 52), "
          "Sharpe (CAGR minus the settings sheet's risk-free rate, over volatility), the "
          "worst calendar month, the share of months up; all empty under 35 days of history, "
          "CAGR and Sharpe empty under 365, Sharpe empty without a rate or a volatility"),
    Entry("owl_stats_benchmark", layout.STATS_BENCHMARK, "read",
          "the same seven for the benchmark's weekly series; empty when it has none"),
    Entry("owl_stats_difference", layout.STATS_DIFFERENCE, "read",
          "owl_stats_portfolio minus owl_stats_benchmark, row by row; a row with either "
          "side empty is empty"),
    Entry("owl_return_difference", layout.RETURN_DIFFERENCE, "read",
          "owl_twr minus owl_benchmark_change_5y; empty when either is"),
    # Realised gain by month (#497), added last too.
    Entry("owl_realized_by_month", layout.REALIZED_BY_MONTH, "read",
          "three rows, this year first, January to December: the realised gain (sales and "
          "returns of capital beyond cost, not dividends, interest or exchange gains) of the "
          "trades dated in that month, in the base currency; 0 in a month with no sale; empty "
          "before the first trade's month, after this month and without trades"),
    # The annualized return's caption (#541), added last too.
    Entry("owl_xirr_note", layout.XIRR_NOTE, "read",
          "the dashboard's caption under the annualized return, in the build's language: one "
          "line saying that owl_xirr is not annualized (the first cash flow is under 365 days "
          "old), else that it weighs the deposits' timing"),
)
# fmt: on

#: The names of the contract sheet's own cells, and what they hold.
OWN: Final = {
    VERSION_NAME: "the contract's version; it goes up when a name is removed or changes meaning",
    LANGUAGE_NAME: 'the language the template was built in: "ko" or "en"',
    BASE_NAME: "the base currency every total, cost and profit is in, written when the "
    "template is built and never changed: KRW, USD, JPY or EUR",
}


def describe() -> dict[str, object]:
    """What `owlfolio layout --json` prints: the version, and each name's description,
    whether the app reads or writes it, and its rows and columns."""
    names = {name: {"about": about, "app": "read", "rows": 1, "cols": 1}
             for name, about in OWN.items()}  # fmt: skip
    for e in ENTRIES:
        rows, cols = e.shape
        names[e.name] = {"about": e.about, "app": e.app, "rows": rows, "cols": cols}
    names["owl_holdings"]["columns"] = described()
    return {"version": CONTRACT_VERSION, "names": names}


def places() -> dict[str, Area]:
    """Where each name sits on the contract sheet: its own cells, then each read's mirror,
    left to right from row 2, under its name in row 1."""
    out, col = {}, 1
    for name in OWN:
        out[name] = Area(Sheet.CONTRACT, get_column_letter(col), 2, get_column_letter(col), 2)
        col += 1
    for e in (e for e in ENTRIES if e.app == "read" and e.mirrored):
        rows, cols = e.shape
        first, last = get_column_letter(col), get_column_letter(col + cols - 1)
        out[e.name] = Area(Sheet.CONTRACT, first, 2, last, 1 + rows)
        col += cols
    return out


def _ref(area: Area) -> str:
    """The reference a name holds: one cell as a cell, a block as a block."""
    if area.rows == area.cols == 1:
        return Cell(area.on, area.first_col, area.first_row).ref()
    return area.ref()


def build(ctx: Build) -> None:
    ws, at = ctx[Sheet.CONTRACT], places()
    cells: dict[str, int | str] = {
        VERSION_NAME: CONTRACT_VERSION,
        LANGUAGE_NAME: "en" if english() else "ko",
        BASE_NAME: ctx.base,
    }
    for e in ENTRIES:
        if e.app == "read" and e.mirrored:
            src = e.source.ref()
            cells[e.name] = f"={src}" if e.shape == (1, 1) else f"=ARRAYFORMULA({src})"
        else:
            ctx.wb.defined_names[e.name] = DefinedName(e.name, attr_text=e.source.ref())
    for name, value in cells.items():
        area = at[name]
        ws[f"{area.first_col}1"] = name
        ws[f"{area.first_col}{area.first_row}"] = value
        ctx.wb.defined_names[name] = DefinedName(name, attr_text=_ref(area))
