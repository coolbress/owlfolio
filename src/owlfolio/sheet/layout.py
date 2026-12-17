"""The one place that owns every position read from outside its own sheet.

Another sheet's formula, an Apps Script or the future app reads these cells;
they are defined here once, and the sheets write and read them through these
names. A position only its own sheet uses stays in that sheet's module.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from openpyxl.utils import column_index_from_string, get_column_letter

from ..trades import SHEET_KINDS
from .labels import Sheet, sheet_name
from .refs import down, sheet
from .style import DOWN, UP


@dataclass(frozen=True)
class Cell:
    """One cell on a named sheet."""

    on: Sheet
    col: str
    row: int

    @property
    def a1(self) -> str:
        return f"{self.col}{self.row}"

    def ref(self) -> str:
        """The absolute reference from another sheet: `'name'!$B$14`."""
        return f"{sheet(sheet_name(self.on))}${self.col}${self.row}"


@dataclass(frozen=True)
class Area:
    """A fixed block of cells on a named sheet."""

    on: Sheet
    first_col: str
    first_row: int
    last_col: str
    last_row: int

    @property
    def a1(self) -> str:
        return f"{self.first_col}{self.first_row}:{self.last_col}{self.last_row}"

    @property
    def rows(self) -> int:
        return self.last_row - self.first_row + 1

    @property
    def cols(self) -> int:
        return (
            column_index_from_string(self.last_col) - column_index_from_string(self.first_col) + 1
        )

    def ref(self) -> str:
        """`'name'!$A$5:$A$10`: the sheet prefix covers both ends."""
        prefix = sheet(sheet_name(self.on))
        return f"{prefix}${self.first_col}${self.first_row}:${self.last_col}${self.last_row}"


def column(on: Sheet, col: str, first: int, last_col: str | None = None) -> str:
    """An open-ended column on `on` from row `first`, the sheet named on both halves."""
    return down(col, first, sheet(sheet_name(on)), last_col)


# ---- Contract sheet
#: The base currency, written when the template is built (`owl_base_currency`, #38). Every
#: formula that compares with the base or asks for a rate into it reads this cell.
BASE: Final = Cell(Sheet.CONTRACT, "C", 2)

# ---- Input sheet
TRADE_FIRST_ROW: Final = 5  # first trade row; the trades calculation sheet uses the same rows
TRADE_ROWS: Final = 1000  # rows styled for trades; more can be added below
TRADE_LAST_ROW: Final = TRADE_FIRST_ROW + TRADE_ROWS - 1
TRADE_COLS: Final = Area(Sheet.INPUT, "A", TRADE_FIRST_ROW, "L", TRADE_LAST_ROW)  # the app writes

# ---- Settings sheet (#47): ②, then ③, then the codes found, so that the two tables a
# person writes show first in a narrow window. Their rows start on the trades' first row.
GOAL: Final = Cell(Sheet.SETTINGS, "J", 5)  # target assets (in the base)
CONTRIBUTION: Final = Cell(Sheet.SETTINGS, "J", 6)  # next amount to put in (in the base)
#: Whether the app writes Google's last exchange rates into this sheet (#182): true or false,
#: true in a blank build; a sheet without it counts as true. No formula reads it.
SAVE_RATES: Final = Cell(Sheet.SETTINGS, "J", 7)
#: The yearly rate Sharpe counts above (#496), a number a person writes; 3% in a new build.
#: Row 13, under the rows the switch's label above is merged over.
RISK_FREE: Final = Cell(Sheet.SETTINGS, "J", 13)
RISK_FREE_DEFAULT: Final = 0.03
SETTINGS_LABEL_COL: Final = "I"  # beside GOAL, CONTRIBUTION, SAVE_RATES and RISK_FREE
#: The ticker settings table: code, name, asset class, target weight, manual price. The app
#: writes it; every reader looks a setting up by the code in its first column.
TICKER_ROWS: Final = 200  # one per holdings slot
TICKER_LAST_ROW: Final = TRADE_FIRST_ROW + TICKER_ROWS - 1
TICKER_SETTINGS: Final = Area(Sheet.SETTINGS, "A", TRADE_FIRST_ROW, "E", TICKER_LAST_ROW)
#: The day each row's manual price was typed, right of the table on the same rows (#154):
#: a name of its own, so the table keeps five columns. The history reads it (#50).
TICKER_PRICE_DATES: Final = Area(Sheet.SETTINGS, "F", TRADE_FIRST_ROW, "F", TICKER_LAST_ROW)
#: The codes found in the trades, read-only, right of ③.
TICKERS_FOUND: Final = Area(Sheet.SETTINGS, "L", TRADE_FIRST_ROW, "M", TICKER_LAST_ROW)


class Set:
    """The ticker settings table's columns (`TICKER_SETTINGS`), the manual price's date
    (`TICKER_PRICE_DATES`), then the table's own check column."""

    CODE, NAME, CLASS, TARGET, MANUAL = "A", "B", "C", "D", "E"
    PRICE_DATE, CHECK = TICKER_PRICE_DATES.first_col, "G"


class Found:
    """The read-only list of codes found in the trades (`TICKERS_FOUND`)."""

    CODE, CHECK = TICKERS_FOUND.first_col, TICKERS_FOUND.last_col


#: Over the automatic columns, on a row above their headings and so in no result area: names
#: the automatic columns a value has blocked (#398). Empty when none is.
BLOCKED_NOTICE: Final = Cell(Sheet.INPUT, "N", 3)


class Check:
    """The input sheet's automatic check columns beside each trade."""

    #: The check message, then what the row's type takes in each coloured cell, one line
    #: (#47), right after the note column, one scroll from the trades (#303, decided
    #: 2026-12-10; they were Q and R).
    MESSAGE, GUIDE = "M", "N"
    #: UNIT: a buy's or a sale's price per unit, its gross amount over its quantity (#47).
    NAME, UNIT, NET_KRW, REALIZED_KRW = "O", "P", "Q", "R"
    #: The message's code for the app (#153), hidden: 1 a problem, 2 a note, empty with none.
    CODE = "S"


class In:
    """The input sheet's trade columns (`TRADE_COLS`); the app writes them in this order.

    ORDER (#72) and ID (#70) are hidden, each between visible columns, so that a sort of
    the rows carries them along (a hidden column at the edge is left behind, measured
    2026-12-02); they are apart so that unhiding ORDER does not show the ID. ORDER stays
    empty until a person numbers a day's rows; ID is text, `t` and 8 Crockford base32
    characters (#70), empty in a blank build, written by the app and read by no calculation.
    """

    # fmt: off
    DAY, ORDER, ACCOUNT, ID, KIND, CODE = "A", "B", "C", "D", "E", "F"
    CUR, QTY, AMOUNT, FEE, TO_ACCOUNT, MEMO = "G", "H", "I", "J", "K", "L"
    # fmt: on
    HIDDEN = (ORDER, ID)


def _beside_trades(col: str) -> Area:
    """`col` on the input sheet, on `TRADE_COLS`' rows, so what grows one grows the other."""
    return Area(Sheet.INPUT, col, TRADE_COLS.first_row, col, TRADE_COLS.last_row)


# Each trade row's check message and its code, which the app reads (#153).
TRADE_CHECKS: Final = _beside_trades(Check.MESSAGE)
TRADE_CHECK_LEVELS: Final = _beside_trades(Check.CODE)


def settings(col: str) -> str:
    """Column `col` of the ticker settings table's rows, from another sheet."""
    t = TICKER_SETTINGS
    return f"{sheet(sheet_name(t.on))}${col}${t.first_row}:${col}${t.last_row}"


# ---- Trades calculation: the input sheet's rows, one for one
class Tx:
    """The trades sheet's columns; the other calculation sheets and views sum them."""

    # fmt: off
    DAY, ACCOUNT, KIND, CODE, CUR_IN, QTY, AMOUNT, FEE = "A", "B", "C", "D", "E", "F", "G", "H"
    TO_ACCOUNT, MEMO, NAME, CUR, RATE, GROSS, NET, NET_KRW = "I", "J", "K", "L", "M", "N", "O", "P"
    CASH, KRW_FX, REALIZED, REALIZED_KRW, INCOME_KRW = "Q", "R", "S", "T", "U"
    FX_GAIN, FLOW, HELD, COST, COST_KRW, MONTH, ORDER = "V", "W", "X", "Y", "Z", "AA", "AB"
    FX_BEFORE, FX_AFTER, FX_COST, AT_TODAY = "AC", "AD", "AE", "AF"
    FX_FLIP, FX_SIGN, FX_EXCESS, FX_RAW, FX_COVER, FX_SHORT = "AG", "AH", "AI", "AJ", "AK", "AL"
    TAX, MONTH_NUM, FLOW_DAY, HOLD_ORDER, YEAR = "AM", "AN", "AO", "AP", "AQ"
    FX_ADD, FX_LOG, FX_GONE, FX_LOGSUM, FX_EPOCH = "AR", "AS", "AT", "AU", "AV"
    FX_WEIGHTED, FX_COST_BEFORE, QTY_CHANGE, HELD_BEFORE = "AW", "AX", "AY", "AZ"
    KEEP, KEEP_LOG, SOLD_ALL, LOGSUM, EPOCH = "BA", "BB", "BC", "BD", "BE"
    WEIGHTED, WEIGHTED_KRW, COST_BEFORE, COST_KRW_BEFORE = "BF", "BG", "BH", "BI"
    COST_CHANGE, COST_KRW_CHANGE, FX_COST_CHANGE, SAME_DAY = "BJ", "BK", "BL", "BM"
    # An exchange between two foreign currencies (#49): CUR is the currency given, which
    # leaves as a withdrawal does; the currency received is CUR2, with the amount CASH2
    # and the cost carried FX2_ADD, solved for every such row at once.
    CUR2, CASH2, FX2_LOGSUM, FX2_EPOCH, FX2_SIGN = "BN", "BO", "BP", "BQ", "BR"
    FX_KNOWN, FX2_ADD, FX2_WEIGHTED = "BS", "BT", "BU"
    # A return of capital (#75) lowers a code's cost by the money back, never below zero:
    # in the units the cost is kept in (its running sum, COST_RAW) the cost left is the sum
    # plus COVER, what the sum fell below zero at most, and the part beyond the cost is the
    # growth of COVER. The cost in the base shrinks by the same ratio (KEEP_K), so it has
    # its own running product, in logarithms, and its own rounds.
    COST_RAW, COVER, COVER_BEFORE = "BV", "BW", "BX"
    KEEP_K, KEEP_K_LOG, SOLD_K, LOGSUM_K, EPOCH_K = "BY", "BZ", "CA", "CB", "CC"
    # A transfer (#75) from its account to another: the shares moved, what moved in the
    # base (shares at the code's average cost, money at its worth) and the other account.
    # All empty or 0 on every other row, and on a transfer with no other account.
    MOVED_QTY, MOVED_KRW, MOVED_TO = "CD", "CE", "CF"
    MOVED_SHORT = "CG"  # 1 where the account had fewer shares than it moves or sells
    # A corporate action (#75): the old code given up, what the trades alone change the
    # quantity by, the old shares given up where the action applies (else ""), and the
    # change of the old code's quantity.
    CODE2, TRADE_QTY, CORP_GONE, CHANGE2 = "CH", "CI", "CJ", "CK"
    # Its cost: the part left on the old code (and its log, and 1 when none is left), what
    # the trades alone weigh in both currencies, and the change of the old code's cost.
    KEEP2, KEEP2_LOG, SOLD2, WEIGHTED_T, WEIGHTED_T_KRW = "CL", "CM", "CN", "CO", "CP"
    COST2_CHANGE, COST2_KRW_CHANGE = "CQ", "CR"
    WRONG_QTY = "CS"  # 1 on a buy or a sale left out for its quantity (#224)
    # 1 on a money row the totals take in with no amount, its check showing an earlier
    # message (#372): the warning counts it beside the rows marked for their amount.
    NO_AMOUNT = "CT"
    DAY_RATE = "CU"  # the currency's past rate on the row's day, "" when there is none (#50)
    FLOW_OWN = "CV"  # FLOW in the row's currency: the history values it at the day's rate
    # fmt: on


# ---- Holdings calculation: one row per code, in first-appearance order
HOLDING_FIRST_ROW: Final = 5
HOLDING_SLOTS: Final = 200  # rows laid out for GOOGLEFINANCE calls
HOLDING_LAST_ROW: Final = HOLDING_FIRST_ROW + HOLDING_SLOTS - 1
HOLDING_READ: Final = Area(Sheet.HOLDINGS, "A", HOLDING_FIRST_ROW, "AL", HOLDING_LAST_ROW)  # app
HOLDING_LIVE: Final = "AF"  # live price; AG saved price, AH saved day, AI saved code
HOLDING_SAVED: Final = Area(Sheet.HOLDINGS, "AG", HOLDING_FIRST_ROW, "AI", HOLDING_LAST_ROW)
#: 1 on a held code valued at 0 for want of a price, beside `HOLDING_READ`, outside it (#155).
HOLDING_NO_QUOTE: Final = Area(Sheet.HOLDINGS, "AY", HOLDING_FIRST_ROW, "AY", HOLDING_LAST_ROW)


class Hold:
    """The holdings sheet's columns, one code per row; the views and the app read them."""

    # fmt: off
    CODE, NAME, CUR, CLASS, MANUAL = HOLDING_READ.first_col, "B", "C", "D", "E"
    QTY, AVG, PRICE, CHANGE, POS52 = "F", "G", "H", "I", "J"
    COST, VALUE, PL, RET, RATE = "K", "L", "M", "N", "O"
    COST_KRW, VALUE_KRW, PL_KRW, RET_KRW = "P", "Q", "R", "S"
    WEIGHT, TODAY_KRW, REALIZED, DIV = "U", "W", "X", "Y"  # T held the dollar value (#38)
    TOTAL_PL, VALUE_RANK, LOW52, HIGH52, QUOTE = "Z", "AB", "AC", "AD", "AE"
    LIVE = HOLDING_LIVE
    # The record script's three columns: saved price, the day it was saved, the code.
    SAVED, SAVED_DAY, SAVED_CODE = (get_column_letter(column_index_from_string(
        HOLDING_SAVED.first_col) + i) for i in range(3))
    USING_SAVED, DIV12, DIV_RANK, PL_RANK = "AJ", "AL", "AM", "AN"
    HELD_ORDER, CLOSED_ORDER, GF_NAME, GF_CUR = "AO", "AP", "AQ", "AR"
    NAME_SET, CLASS_SET, CUR_SET, ROW = "AS", "AT", "AU", "BA"
    # The code's row in the ticker settings table, and the target weight set there.
    SET_ROW, TARGET = "AV", "AW"
    CUR_OWN = "AX"  # the code's currency before an old stock's is taken (#75)
    NO_QUOTE = HOLDING_NO_QUOTE.first_col  # the app reads it by name (#155)
    # The rebalance sheet's (#299): the code's row in its table (held now or given a target,
    # in holdings order; else 0), its weight in the total less its target, what it lacks of
    # its target at the total plus the new money, and its distance from the target.
    RB_ORDER, RB_GAP, RB_NEED, RB_DIST = "AZ", "BB", "BC", "BD"
    # fmt: on


# ---- Currency calculation: one row per currency, KRW first
CURRENCY_FIRST_ROW: Final = 5
CURRENCY_SLOTS: Final = 12
CURRENCY_LAST_ROW: Final = CURRENCY_FIRST_ROW + CURRENCY_SLOTS - 1
CURRENCY_READ: Final = Area(Sheet.CURRENCIES, "A", CURRENCY_FIRST_ROW, "H", CURRENCY_LAST_ROW)
CURRENCY_LIVE: Final = "W"  # live rate
LIVE_RATES: Final = Area(Sheet.CURRENCIES, CURRENCY_LIVE, CURRENCY_FIRST_ROW, CURRENCY_LIVE,
                         CURRENCY_LAST_ROW)  # fmt: skip
CURRENCY_SAVED: Final = Area(Sheet.CURRENCIES, "X", CURRENCY_FIRST_ROW, "Y", CURRENCY_LAST_ROW)
#: The day each saved rate was saved, one cell per row of `CURRENCY_SAVED`, five columns to its
#: right (#130; decided 2026-12-10): the sheet is hidden and the app finds it by name, and no
#: column after the rate moves.
CURRENCY_SAVED_DAYS: Final = Area(Sheet.CURRENCIES, "AC", CURRENCY_FIRST_ROW, "AC",
                                  CURRENCY_LAST_ROW)  # fmt: skip
TOTAL_KRW: Final = Cell(Sheet.CURRENCIES, "F", 3)
#: The codes listed past the twelfth slot, which have no rate and count as 0 (#259); "" when
#: there are none. The dashboard's warning names them too.
UNCOUNTED_CURRENCIES: Final = Cell(Sheet.CURRENCIES, "A", 3)
FX_GAIN_OPEN: Final = Cell(Sheet.CURRENCIES, "J", 3)  # unrealised FX gain on foreign cash
#: The foreign currency held with the largest value in the base, "" when none is held: the
#: dashboard's average-rate line and the currency sheet's rate cards follow it (#38).
TOP_FOREIGN: Final = Cell(Sheet.CURRENCIES, "L", 3)
#: The foreign currency the person picked on the dashboard (`CURRENCY_CHOICE`) when it is
#: held, else the largest: what those two follow (#48). "" when none is held.
CHOSEN_FOREIGN: Final = Cell(Sheet.CURRENCIES, "L", 2)  # row 4 is the table's headings
#: What one unit of the currency picked in `VIEW_CURRENCY` is worth in the base, held or not:
#: the rate the sheet already uses for a held one, Google's for one that is not. "" when there
#: is none to show: the placeholder, the base, or a rate that could not be had (#48).
VIEW_RATE: Final = Cell(Sheet.CURRENCIES, "O", 2)
#: The drop-down on the right of the dashboard's "worth a look" rule: `Auto (largest
#: foreign currency)` or a currency the build lists. A pick that is no longer held is Auto.
CURRENCY_CHOICE: Final = Cell(Sheet.DASHBOARD, "S", 20)
#: The drop-down at the right of the number band's heading (#498): the placeholder (nothing
#: shown) or a currency the build lists but the base; the band's five amounts, the total,
#: today's change, money put in, what was made and the goal, are then shown in it (#48, #501).
VIEW_CURRENCY: Final = Cell(Sheet.DASHBOARD, "U", 4)
KRW_ASSETS: Final = Cell(Sheet.CURRENCIES, "L", 5)
FOREIGN_ASSETS: Final = Cell(Sheet.CURRENCIES, "M", 5)


class Cur:
    """The currency sheet's columns, one currency per row; the views read them by row."""

    # The rate is into the base and KRW is the value in the base; G held the dollar value (#38).
    CODE, STOCK, CASH, SUM, RATE, KRW, SHARE = "A", "B", "C", "D", "E", "F", "H"
    FX_OPEN = "J"  # unrealised FX gain on the cash left
    BOUGHT, SPENT, AVG_BUY, SOLD, GOT, AVG_SELL = "N", "O", "P", "Q", "R", "S"
    FX_GAIN, NOW, VS_BUY = "T", "U", "V"
    SAVED, SAVED_CODE = CURRENCY_SAVED.first_col, CURRENCY_SAVED.last_col  # the script writes
    # Google's rate through the dollar, the latest exchange's own rate, and that exchange's
    # date when its rate is the one used (#47).
    VIA_USD, TRADE_RATE, TRADE_DAY = "Z", "AA", "AB"
    SAVED_DAY = CURRENCY_SAVED_DAYS.first_col  # the script writes
    # The saved rate when it is the one used (#130): its day when that is a date, else 1 in
    # the second, so the dashboard names the currency with the day or says it is unknown.
    SAVED_USED_DAY, SAVED_USED_UNKNOWN = "AD", "AE"
    # The row's place in the views (#258): the base 1, then the foreign currencies by value in
    # the base, largest first. The rows stay in list order; the views read through this.
    RANK = "AF"


# ---- Past rates ("지난 환율", #50): two columns, the day and the rate, per foreign currency
#: Days before the first trade the rates start, so that a trade on a holiday finds one.
PAST_RATE_LEAD: Final = 10
PAST_RATE_CODE_ROW: Final = 3  # each currency's code, over its first column
#: A row a day at most, almost 22 years; a longer history starts later, not past the end.
PAST_RATES: Final = Area(Sheet.PAST_RATES, "A", 5, get_column_letter(2 * (CURRENCY_SLOTS - 1)),
                         8004)  # fmt: skip


def past_rate_cols(slot: int) -> tuple[str, str]:
    """The day's and the rate's column of the currency `slot` rows below the base on the
    currency sheet (1 is the first foreign currency)."""
    return get_column_letter(2 * slot - 1), get_column_letter(2 * slot)


# ---- Past closes ("지난 시세", #50): the codes the history needs, then two columns, the day
# and the close, for each of the first hundred
#: How far back the history of total assets goes (decided 2026-12-13).
HISTORY_YEARS: Final = 5
#: The history's first day: the first trade's, or `HISTORY_YEARS` before today when later.
HISTORY_START: Final = Cell(Sheet.PAST_CLOSES, "A", 3)
CLOSE_SLOTS: Final = 100
#: A row a day at most, from `PAST_RATE_LEAD` days before the history to today.
PAST_CLOSES: Final = Area(Sheet.PAST_CLOSES, "C", 5, get_column_letter(2 * CLOSE_SLOTS + 2),
                          5 + 366 * HISTORY_YEARS + PAST_RATE_LEAD)  # fmt: skip
#: Every code held in the history, the ones held now first: the k-th row's has the k-th
#: slot, and the rows past `CLOSE_SLOTS` have none.
CLOSE_CODES: Final = Area(Sheet.PAST_CLOSES, "A", PAST_CLOSES.first_row, "A",
                          PAST_CLOSES.last_row)  # fmt: skip
#: The codes past the slots.
CLOSE_CODES_PAST: Final = Area(Sheet.PAST_CLOSES, "A", PAST_CLOSES.first_row + CLOSE_SLOTS, "A",
                               PAST_CLOSES.last_row)  # fmt: skip
CLOSE_STARTS: Final = "B"  # beside each code with a slot, the day its closes start


def past_close_cols(slot: int) -> tuple[str, str]:
    """The day's and the close's column of slot `slot`, from 1. Over them, on row 3, the code
    and how many of Google's units make one of the code's currency (100 for pence)."""
    return get_column_letter(2 * slot + 1), get_column_letter(2 * slot + 2)


# ---- Daily assets ("날짜별 자산", #50): one row for each day of the history, oldest first
#: The day, total assets, net deposits, the part valued by hand, and the worth of the codes
#: past the hundred that get their closes.
DAILY_COLS: Final = ("A", "B", "C", "D", "E")
DAILY_COUNT: Final = Cell(Sheet.DAILY_ASSETS, "A", 3)  # how many days; 0 without a trade
DAILY_CODE_ROW: Final = 3  # the currency or the code, over its columns
DAILY_ASSETS: Final = Area(Sheet.DAILY_ASSETS, "A", 5,
                           get_column_letter(5 + 2 * CURRENCY_SLOTS + 2 * CLOSE_SLOTS),
                           5 + 366 * HISTORY_YEARS)  # fmt: skip
#: Right of the codes: money put in and taken out on the day, its return, the index the days
#: chain into, the index's highest so far and the drawdown from it.
DAILY_RETURN_COLS: Final = tuple(get_column_letter(DAILY_ASSETS.cols + n) for n in range(1, 7))


def history(col: str) -> str:
    """Column `col` of the daily assets from another sheet, the history's days only: the
    last one is today. Without a trade it is one row that holds ""."""
    prefix, count = sheet(sheet_name(Sheet.DAILY_ASSETS)), DAILY_COUNT.ref()
    first, last = DAILY_ASSETS.first_row, DAILY_ASSETS.last_row
    return (f"{prefix}${col}${first}:"
            f"INDEX({prefix}${col}${first}:${col}${last},MAX({count},1))")  # fmt: skip


# ---- Weekly assets ("주별 자산", #494): one row a week of the daily assets, oldest first
#: A week ends on a Sunday (7 in `WEEKDAY(day,2)`), and the last row is today, whatever its day.
WEEK_END_DAY: Final = 7
#: The history is five years at most, which holds 261 Sundays at most, and today is one more
#: row when it is not one of them (`tests/test_weekly_assets.py` counts them for every day).
WEEKS: Final = 5 * 52 + 2
#: The week's last day, total assets and net deposits on that day, as the daily sheet has them.
WEEKLY_ASSETS: Final = Area(Sheet.WEEKLY_ASSETS, "A", 5, "C", 5 + WEEKS - 1)

#: The chosen benchmark on the same weeks (#495): its close, its return since the history's
#: first day and the portfolio's time-weighted return since that day, beside the dates in A.
WEEKLY_BENCHMARK: Final = Area(Sheet.WEEKLY_BENCH, "B", 5, "D", 5 + WEEKS - 1)
#: The dashboard's two time charts print a label on every week unless the labels are cells:
#: the week's year and month on the first week and on each January and July, "" on the rest
#: (#499). Beside each sheet's weeks, not read by the app.
WEEKLY_LABELS: Final = Area(Sheet.WEEKLY_ASSETS, "D", 5, "D", 5 + WEEKS - 1)
BENCH_LABELS: Final = Area(Sheet.WEEKLY_BENCH, "E", 5, "E", 5 + WEEKS - 1)
#: The benchmark's change over `owl_twr`'s period, today; the history's first day is the
#: later of the first trade day and five years ago (`HISTORY_START`).
BENCH_CHANGE_5Y: Final = Cell(Sheet.WEEKLY_BENCH, "A", 3)
BENCH_START_CLOSE: Final = Cell(Sheet.WEEKLY_BENCH, "B", 3)
BENCH_START_RATE: Final = Cell(Sheet.WEEKLY_BENCH, "C", 3)
BENCH_RATE_NOW: Final = Cell(Sheet.WEEKLY_BENCH, "D", 3)
BENCH_PRICE_NOW: Final = Cell(Sheet.WEEKLY_BENCH, "E", 3)
#: Google's daily closes of the index (F, G) and rates of its currency (H, I) from that day:
#: five years of days at most, and a little over.
BENCH_HISTORY: Final = Area(Sheet.WEEKLY_BENCH, "F", 5, "I", 5 + HISTORY_YEARS * 366 + 20)
#: The statistics of the weekly series (#496), seven rows each, the portfolio's, the
#: benchmark's and the difference; under them, the plain return difference.
STATS_PORTFOLIO: Final = Area(Sheet.WEEKLY_BENCH, "K", 5, "K", 11)
STATS_BENCHMARK: Final = Area(Sheet.WEEKLY_BENCH, "L", 5, "L", 11)
STATS_DIFFERENCE: Final = Area(Sheet.WEEKLY_BENCH, "M", 5, "M", 11)
RETURN_DIFFERENCE: Final = Cell(Sheet.WEEKLY_BENCH, "M", 12)
#: Less history than this and every statistic is empty; under a year, CAGR and Sharpe are.
STATS_MIN_DAYS: Final = 35
STATS_YEAR: Final = 365


def daily_currency_cols(slot: int) -> tuple[str, str]:
    """The rate's column of currency slot `slot`, from 0, the base, and its cash's: the rates
    stand side by side, then the cash, which ends where the codes start."""
    return get_column_letter(6 + slot), get_column_letter(6 + CURRENCY_SLOTS + slot)


def daily_code_cols(slot: int) -> tuple[str, str]:
    """The columns of the code with the closes of slot `slot`, from 1: its worth at the close,
    then at a typed price or at cost."""
    first = 4 + 2 * CURRENCY_SLOTS + 2 * slot
    return get_column_letter(first), get_column_letter(first + 1)


# ---- Lists and core values ("환율과 목록")
CURRENCY_LIST: Final = Area(Sheet.LISTS, "A", 5, "A", 10)
ACCOUNT_LIST: Final = Area(Sheet.LISTS, "F", 5, "F", 14)  # the app reads ten
CLASS_LIST: Final = Cell(Sheet.LISTS, "J", 5)  # asset classes spill down; the dashboard reads
#: This language's names, in drop-down order: one row for each of `SHEET_KINDS`.
KIND_LIST: Final = Area(Sheet.LISTS, "H", 5, "H", 5 + len(SHEET_KINDS) - 1)
#: Every word for a type (H) and its code (I), this language's names first, in
#: `KIND_LIST`'s order; the rows left over stay empty for words added later.
KIND_ALIASES: Final = Area(Sheet.LISTS, "H", 5, "I", 34)
#: The core values; the old script read the whole column, the app reads each by name. B25 is
#: empty since #38 removed the dollar's rate.
CORE: Final = Area(Sheet.LISTS, "B", 14, "B", 25)
TRACK_CASH: Final = Cell(Sheet.LISTS, "B", 14)  # TRACKED or UNTRACKED
TRACKED, UNTRACKED = "yes", "no"  # codes: the app reads them, no formula shows them


def column_area(area: Area, col: str) -> str:
    """One column of a fixed area, as an absolute reference from another sheet."""
    prefix = sheet(sheet_name(area.on))
    return f"{prefix}${col}${area.first_row}:${col}${area.last_row}"


def kind_code(typed: str, table: str | None = None) -> str:
    """The code of the type word `typed` (a cell or a range in an array formula), in
    the language built, or "" for a word it does not have. `table` replaces the alias table's
    reference where a plain one cannot be used (a conditional format's INDIRECT)."""
    return f'IFERROR(VLOOKUP(TRIM({typed}),{table or KIND_ALIASES.ref()},2,FALSE),"")'


TOTAL: Final = Cell(Sheet.LISTS, "B", 16)  # total assets (base); the record script reads
NET_IN: Final = Cell(Sheet.LISTS, "B", 17)  # net deposits (base); the record script reads
XIRR: Final = Cell(Sheet.LISTS, "B", 18)
SP500: Final = Cell(Sheet.LISTS, "B", 19)
KOSPI: Final = Cell(Sheet.LISTS, "B", 20)
#: The index the person compares with (#48): the drop-down on the dashboard's benchmark block,
#: the table of names and tickers it is read through, and the chosen index's change since the
#: first trade day and its name, which the app reads under names that name no index. Rows
#: B25 and B26 above are taken, so these sit below the warning kinds. The change is in the
#: base (piece 3), through the pair of the index's currency (`BENCH_CUR`) and the base: the
#: pair's rate today over its rate on the first day (`BENCH_FX`, empty when the pair gives
#: none), and a few words saying how the number is shown, or why there is none (`BENCH_NOTE`).
BENCH_CHOICE: Final = Cell(Sheet.DASHBOARD, "V", 28)  # the benchmark block's drop-down
BENCHMARKS: Final = Area(Sheet.LISTS, "X", 5, "Z", 14)  # name, ticker, currency
BENCH_CHANGE: Final = Cell(Sheet.LISTS, "B", 38)
BENCH_NAME: Final = Cell(Sheet.LISTS, "B", 39)
BENCH_CUR: Final = Cell(Sheet.LISTS, "B", 40)
BENCH_FX: Final = Cell(Sheet.LISTS, "B", 41)
BENCH_NOTE: Final = Cell(Sheet.LISTS, "B", 42)
FROM_PEAK: Final = Cell(Sheet.LISTS, "B", 21)
#: A fall smaller than this shows as 0.0%, so it counts as the peak (#50).
AT_PEAK: Final = 0.0005
FIRST_DAY: Final = Cell(Sheet.LISTS, "B", 22)
TWR: Final = Cell(Sheet.LISTS, "B", 23)
MAX_DRAWDOWN: Final = Cell(Sheet.LISTS, "B", 24)  # B25 held the dollar's rate in won (#38)
MONTHS: Final = Area(Sheet.LISTS, "S", 5, "V", 16)  # last 12 months: month, in, realised, income
#: Realised gain by year and month (#497): three years, newest first, January to December.
#: The year itself is in the column left of the block, so the block is the twelve months.
REALIZED_BY_MONTH: Final = Area(Sheet.LISTS, "AN", 5, "AY", 7)
REALIZED_YEAR_COL: Final = "AM"
#: Small values Home reads by name (#493), worked out here: the return rate (gain over net
#: deposits), today's change of the holdings in the base and its rate, then the asset
#: classes held with their shares, largest first, cash a row too; one short line per watch
#: signal in `SIGNAL_KEYS`' order; and each part of the gain over the total gain. B46 holds
#: `MADE` below.
RETURN_RATE: Final = Cell(Sheet.LISTS, "B", 43)
TODAY_CHANGE: Final = Cell(Sheet.LISTS, "B", 44)
TODAY_CHANGE_RATE: Final = Cell(Sheet.LISTS, "B", 45)
CLASS_SHARES: Final = Area(Sheet.LISTS, "AF", 5, "AG", 12)
#: The class list the dashboard shows (names on O, shares on R, five rows; a share is "" where
#: there is no class), and the doughnut's own numbers beside the lists sheet's blocks: each
#: share as a number, 0 where there is none. Google Sheets draws its text for a chart with no
#: data over a range with nothing but "", and an empty box over one that holds numbers (#499).
CLASS_LIST_NAMES: Final = Area(Sheet.DASHBOARD, "O", 55, "O", 59)
CLASS_LIST_SHARES: Final = Area(Sheet.DASHBOARD, "R", 55, "R", 59)
CLASS_CHART: Final = Area(Sheet.LISTS, "AL", 5, "AL", 9)
SIGNAL_SHORT: Final = Area(Sheet.LISTS, "AI", 5, "AI", 10)
PARTS_SHARE: Final = Area(Sheet.LISTS, "AK", 5, "AK", 8)


class Month:
    """The month table's columns (`MONTHS`); the dashboard charts the last three."""

    MONTH, NET_IN, REALIZED, INCOME = "S", "T", "U", "V"


RANK_ROW: Final = Area(Sheet.LISTS, "R", 5, "R", 14)  # the holdings row of the k-th largest

# In-cell chart options (SPARKLINE's last argument), stacked from L5 with a gap row.
SPARK_OPTIONS: Final[tuple[tuple[str, tuple[tuple[str, str | int | bool], ...]], ...]] = (
    ("acc", (("charttype", "bar"), ("max", 1), ("color1", "#FFA028"))),
    ("muted", (("charttype", "bar"), ("max", 1), ("color1", "#5A5A5A"))),
    ("up", (("charttype", "bar"), ("max", 1), ("color1", f"#{UP}"))),
    ("down", (("charttype", "bar"), ("max", 1), ("color1", f"#{DOWN}"))),
    ("stack", (("charttype", "bar"), ("color1", "#FFA028"), ("color2", "#4AF6C3"))),
    ("line", (("charttype", "line"), ("color", "#FFA028"), ("linewidth", 2))),
    ("down_rtl", (("charttype", "bar"), ("max", 1), ("color1", f"#{DOWN}"), ("rtl", True))),
    ("col", (("charttype", "column"), ("color", "#FFA028"), ("negcolor", f"#{DOWN}"))),
    ("colpl", (("charttype", "column"), ("color", f"#{UP}"), ("negcolor", f"#{DOWN}"))),
    ("goal", (("charttype", "bar"), ("max", 1), ("color1", "#4AF6C3"))),
)


def _spark_areas() -> dict[str, Area]:
    areas, row = {}, 5
    for name, options in SPARK_OPTIONS:
        areas[name] = Area(Sheet.LISTS, "L", row, "M", row + len(options) - 1)
        row += len(options) + 1
    return areas


SPARK: Final = _spark_areas()

#: The old asset record (day, total, net deposits), which the old script wrote. Nothing reads
#: it since the history is calculated (#50); its name stays in the contract until #149.
RECORD: Final = Area(Sheet.LISTS, "AB", 5, "AD", 504)

# ---- Performance: the daily assets, newest day first
#: Day, total assets, net deposits, gain, the day's return, the index, its highest so far, the
#: drawdown and the share valued by hand. One formula, in its first cell, fills it.
PERF_TABLE: Final = Area(Sheet.PERFORMANCE, "B", 48, "J", 47 + DAILY_ASSETS.rows)


def nth(first: str, col: str) -> int:
    """`col`'s place in a range that starts at column `first` (1 for `first`), for VLOOKUP."""
    return column_index_from_string(col) - column_index_from_string(first) + 1


def trades(col: str) -> str:
    """Column `col` of the trades calculation sheet, from its first data row on."""
    return column(Sheet.TRADES, col, TRADE_FIRST_ROW)


#: How long a record must be before its return is annualized (#290): the Global Investment
#: Performance Standards do not annualize a period shorter than a year.
YEAR_DAYS: Final = 365


def short_record() -> str:
    """True while the first cash flow (`Tx.FLOW` not 0) is less than `YEAR_DAYS` before
    today; false without cash flows, where MINIFS gives 0."""
    days, flows = trades(Tx.FLOW_DAY), trades(Tx.FLOW)
    return f'TODAY()-MINIFS({days},{flows},"<>0")<{YEAR_DAYS}'


def xirr_caption(short: str, sub: str) -> str:
    """The caption under the annualized return's card: `short` while `XIRR` is not
    annualized (`short_record`), else `sub`. The dashboard and the performance sheet share it."""
    return f'=IF({short_record()},"{short}","{sub}")'


def holdings(col: str) -> str:
    """Column `col` of the holdings calculation sheet, from its first data row on."""
    return column(Sheet.HOLDINGS, col, HOLDING_FIRST_ROW)


# ---- Rebalance: the cards and the per-code verdicts the dashboard reads
RB_VERDICT: Final = Area(Sheet.REBALANCE, "J", 23, "J", 72)  # 50 codes, ticker-table order
#: Each code's weight minus its target; beyond the tolerance either way is a buy or a
#: sell. The dashboard counts these, not the verdict's words.
RB_GAP: Final = Area(Sheet.REBALANCE, "I", 23, "I", 72)
RB_TARGET_SUM: Final = Cell(Sheet.REBALANCE, "B", 4)
RB_FURTHEST: Final = Cell(Sheet.REBALANCE, "G", 4)  # the code furthest from its target
RB_FURTHEST_GAP: Final = Cell(Sheet.REBALANCE, "G", 5)
RB_TOLERANCE: Final = Cell(Sheet.REBALANCE, "M", 4)
RB_LAST_ROW: Final = RB_VERDICT.last_row + 1  # the footnote; the finalize step trims below it

# ---- Dashboard and dividends cells the app reads
#: The dashboard's warning line: the first warning that applies, then a count of the rest
#: (#300). The line is one row high and does not wrap.
WARNING: Final = Cell(Sheet.DASHBOARD, "B", 3)  # under the header row (#498)
#: Each kind of warning in a cell of its own, in the line's order (#224); "" when it does not
#: apply. B25 above stays empty (#38).
WARNING_KINDS: Final = Area(Sheet.LISTS, "B", 27, "B", 37)
#: Every warning in full, the kinds joined in order: what the app reads as `owl_warning`.
WARNING_FULL: Final = Cell(Sheet.LISTS, "B", 26)
#: "What was made": total assets less money put in, in the base always. The dashboard's card
#: shows it in the picked currency (#501), so the app reads this cell, not the card.
MADE: Final = Cell(Sheet.LISTS, "B", 46)
#: The caption under the annualized return's card (`xirr_caption`): the dashboard's own words
#: in the sheet's language, saying whether `XIRR` is annualized. The app reads this cell, so
#: it need not guess from the figure (#541).
XIRR_NOTE: Final = Cell(Sheet.DASHBOARD, "S", 8)
#: Each signal's verdict code (1 warn, 2 note, 3 good), the watch list's tag, one row per key
#: below, in this order: the app reads each by its key's name, so a row moved or added
#: changes the contract.
SIGNAL_CODES: Final = Area(Sheet.DASHBOARD, "B", 21, "B", 26)
SIGNAL_NAME_COL: Final = "C"  # beside its tag, the signal's name
SIGNAL_TEXT_COL: Final = "E"  # then its sentence, to the right edge
#: The watch list in the order the app reads it (name, code, sentence): the dashboard draws
#: the tag first (#498), so the lists sheet copies the three into this order.
SIGNALS: Final = Area(Sheet.LISTS, "BA", 5, "BC", 10)
SIGNAL_KEYS: Final = ("focus", "targets", "cash", "fx", "dividends", "drawdown")
#: Where the gain came from, in the order the app reads it: the label, then the amount in the
#: third column. The dashboard shows these rows sorted by size (`GAIN_BARS`).
PARTS: Final = Area(Sheet.LISTS, "BE", 5, "BG", 8)
#: The dashboard's four bars (#498): name, loss, gain, amount and share; the total is under it.
GAIN_BARS: Final = Area(Sheet.DASHBOARD, "B", 46, "K", 49)
DIV_YTD: Final = Cell(Sheet.DIVIDENDS, "B", 4)
DIV_TTM: Final = Cell(Sheet.DIVIDENDS, "C", 4)
#: The bottom of the dashboard: every warning that applies, one a row from the top, under a
#: heading on the row above (#300). The warning line points here.
WARNING_LIST: Final = Area(Sheet.DASHBOARD, "B", 68, "Y", 67 + WARNING_KINDS.rows)
DASH_LAST_ROW: Final = WARNING_LIST.last_row  # the finalize step trims below it
DIV_PAYERS: Final = Area(Sheet.DIVIDENDS, "B", 15, "U", 29)  # 15 codes, largest income first
DIV_LAST_ROW: Final = DIV_PAYERS.last_row + 2  # interest row, then the footnote
#: Under the title bar, headings, totals and warning line, one block (#347): up to 40 held
#: codes, largest first, a blank row, the sold-out title and headings, up to 10 sold-out
#: codes. The sold-out table starts right under the last held code; a note closes the block.
HV_HELD_ROWS, HV_SOLD_ROWS = 40, 10
HV_HELD: Final = Area(Sheet.HOLDINGS_VIEW, "B", 5, "P", 4 + HV_HELD_ROWS)
HV_BLOCK: Final = Area(Sheet.HOLDINGS_VIEW, "B", 5, "P", HV_HELD.last_row + 3 + HV_SOLD_ROWS)
HV_LAST_ROW: Final = HV_BLOCK.last_row + 1
#: The currency view's by-currency rows, the base and five more, apart from the app's
#: `CURRENCY_LIST`; the last one sums what the rows above do not show (#150).
CV_ROWS: Final = 6
CV_TREND_FIRST: Final = 28  # the currency view's rate trends, one row per foreign currency
CV_LAST_ROW: Final = CV_TREND_FIRST + CV_ROWS - 2  # less the base, less one
GD_LAST_ROW: Final = 101  # the guide's last line; its Apps Script sections are not ported
