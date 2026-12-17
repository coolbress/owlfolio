"""The English words, one table per Korean table in `labels`, with the same keys.

A table not here yet is still Korean in an English build; the build stops when
a table here has a key more or less than its Korean one (#36). The keys are the
internal ids as text, so that this module needs nothing from `labels`.

The guide sheet's tables are in `labels_guide_en` (#135) and imported here.
"""

from __future__ import annotations

from ..trades import Kind
from .labels_guide_en import GUIDE as GUIDE
from .labels_guide_en import GUIDE_EXAMPLE_EXTRA as GUIDE_EXAMPLE_EXTRA
from .labels_guide_en import GUIDE_EXAMPLE_HEADS as GUIDE_EXAMPLE_HEADS
from .labels_guide_en import GUIDE_EXAMPLES as GUIDE_EXAMPLES
from .labels_guide_en import GUIDE_FIELD_HEADS as GUIDE_FIELD_HEADS
from .labels_guide_en import GUIDE_FIELD_ROWS as GUIDE_FIELD_ROWS
from .labels_guide_en import GUIDE_FX_STEP as GUIDE_FX_STEP
from .labels_guide_en import GUIDE_GLANCE as GUIDE_GLANCE
from .labels_guide_en import GUIDE_HOW as GUIDE_HOW
from .labels_guide_en import GUIDE_SHEETS as GUIDE_SHEETS
from .labels_guide_en import GUIDE_START as GUIDE_START
from .labels_guide_en import GUIDE_STUCK_HEADS as GUIDE_STUCK_HEADS
from .labels_guide_en import GUIDE_STUCK_ROWS as GUIDE_STUCK_ROWS

SHEET_NAMES: dict[str, str] = {
    "dashboard": "Dashboard",
    "input": "Input",
    "settings": "Settings",
    "holdings_view": "Holdings",
    "currency_view": "Currencies",
    "dividends": "Dividends",
    "rebalance": "Rebalance",
    "performance": "Performance",
    "guide": "Guide",
    "check": "Check",
    "trades": "Trade calc",
    "holdings": "Holding calc",
    "currencies": "Currency calc",
    "past_rates": "Past rates",
    "past_closes": "Past closes",
    "daily_assets": "Daily assets",
    "weekly_assets": "Weekly assets",
    "weekly_bench": "Weekly benchmark",
    "lists": "Rates and lists",
    "contract": "App contract",
}

KIND_NAMES: dict[Kind, str] = {
    Kind.DEPOSIT: "Deposit",
    Kind.WITHDRAWAL: "Withdrawal",
    Kind.BUY: "Buy",
    Kind.SELL: "Sell",
    Kind.DIVIDEND: "Dividend",
    Kind.INTEREST: "Interest",
    Kind.FX_BUY: "Buy currency",
    Kind.FX_SELL: "Sell currency",
    Kind.SPLIT: "Split",
    Kind.FEE: "Fee",
    Kind.RETURN_OF_CAPITAL: "Return of capital",
    Kind.TRANSFER: "Transfer",
    Kind.MERGER: "Merger",
    Kind.SPIN_OFF: "Spin-off",
    Kind.DEMERGER: "Demerger",
}
FIELD_NAMES: dict[str, str] = {
    "code": "Code", "currency": "Currency", "quantity": "Quantity", "amount": "Amount",
    "fee": "Fees and tax",
}  # fmt: skip
FIELD_HELP: dict[Kind, tuple[tuple[str, str], ...]] = {
    Kind.DEPOSIT: (("amount", "money in"), ("currency", "blank = base")),
    Kind.WITHDRAWAL: (("amount", "money out"), ("currency", "blank = base")),
    Kind.BUY: (("quantity", "shares"), ("amount", "total before fees and tax")),
    Kind.SELL: (("quantity", "shares"), ("amount", "total before fees and tax")),
    Kind.DIVIDEND: (("amount", "before tax"), ("fee", "tax withheld")),
    Kind.INTEREST: (("amount", "before tax"), ("fee", "tax withheld")),
    Kind.FX_BUY: (("code", "currency bought"), ("quantity", "how much"), ("amount", "paid")),
    Kind.FX_SELL: (("code", "currency sold"), ("quantity", "how much"), ("amount", "received")),
    Kind.SPLIT: (("quantity", "shares added (below 0 for a reverse split)"),),
    Kind.FEE: (("amount", "money out"), ("currency", "blank = base")),
    Kind.RETURN_OF_CAPITAL: (("code", "the stock"), ("amount", "money received")),
    Kind.TRANSFER: (("code", "to move shares"), ("amount", "to move money")),
    Kind.MERGER: (("currency", "old stock"), ("amount", "old shares given")),
    Kind.SPIN_OFF: (("currency", "old stock"), ("amount", "cost share to move (20.26%)")),
    Kind.DEMERGER: (("currency", "old stock"), ("amount", "demerger ratio (0.088)")),
}
#: English words a person may still type for a type besides its name: a renamed
#: type's old English name goes here, and a word read as another type (#75).
KIND_OLD_NAMES: dict[Kind, tuple[str, ...]] = {Kind.SPLIT: ("Stock dividend", "Bonus issue")}

HOLDINGS_CALC: dict[str, str] = {
    "title": "Holding calc",
    "sub": "Works out the quantity, cost and value of each code. Nothing here is edited.",
}
TRADES_CALC: dict[str, str] = {
    "title": "Trade calc",
    "sub": "Takes the trades from the input sheet and works them out. Nothing here is edited. "
    "One formula in row 5 fills each whole column.",
    "unknown_code": "Unknown code",
}
TRADES_CALC_HEADS: dict[str, str] = {
    "A": "Date", "B": "Account", "C": "Type", "D": "Code", "E": "Currency\n(typed)",
    "F": "Quantity", "G": "Amount", "H": "Fees and tax", "I": "To account\n(typed)",
    "J": "Note", "K": "Name", "L": "Currency", "M": "Rate used", "N": "Gross",
    "O": "Settled", "P": "Settled\n(¤)", "Q": "Cash change",
    "R": "¤ cash change\n(exchange)", "S": "Realized gain", "T": "Realized gain\n(¤)",
    "U": "Dividends and interest\n(¤)", "V": "Realized FX gain\n(¤)",
    "W": "Money in or out\n(¤)", "X": "Held\n(after)", "Y": "Cost\n(after)",
    "Z": "Cost\n(¤, after)", "AA": "Month", "AB": "Cash order\n(date, no., type, row)",
    "AC": "FX balance\n(before)", "AD": "FX balance\n(after)", "AE": "FX cost\n(¤, after)",
    "AF": "At the rate\ntoday", "AG": "FX balance\nturns negative", "AH": "FX cost\nsign",
    "AI": "Beyond\nwhat is held", "AJ": "FX running sum\n(unconverted)",
    "AK": "Converted by\nearlier buys", "AL": "Shortfall\nconverted",
    "AM": "Tax withheld\n(¤)", "AN": "Month (number)", "AO": "Date\nfor returns",
    "AP": "Holdings order\n(date, no., type, row)", "AQ": "Year", "AR": "FX cost added",
    "AS": "FX ratio log", "AT": "FX all spent",
    "AU": "FX log sum", "AV": "FX round", "AW": "FX weighted cost",
    "AX": "FX cost\n(¤, before)", "AY": "Quantity change", "AZ": "Held\n(before)",
    "BA": "Ratio kept", "BB": "Ratio log", "BC": "All sold", "BD": "Log sum", "BE": "Round",
    "BF": "Weighted cost", "BG": "Weighted cost\n(¤)", "BH": "Cost\n(before)",
    "BI": "Cost\n(¤, before)", "BJ": "Cost change", "BK": "Cost change\n(¤)",
    "BL": "FX cost change\n(¤)", "BM": "Same-day\nbuy & sell note",
    "BN": "Currency\nreceived", "BO": "Amount\nreceived", "BP": "Received\nlog sum",
    "BQ": "Received\nround", "BR": "Received\nsign", "BS": "Given cost\n(known part)",
    "BT": "Cost carried\n(¤)", "BU": "Cost carried\nweighted",
    # A return of capital lowers the cost (#75).
    "BV": "Cost running sum\n(before ratios)", "BW": "Filled up\nto stay above 0",
    "BX": "Filled up\nto stay above 0\n(before)", "BY": "Cost ratio kept\n(¤)",
    "BZ": "Cost ratio log\n(¤)", "CA": "Cost all spent\n(¤)", "CB": "Cost log sum\n(¤)",
    "CC": "Cost round\n(¤)",
    # A transfer between two accounts (#75).
    "CD": "Shares moved", "CE": "Moved\n(¤)", "CF": "Moved to\naccount",
    "CG": "Account is\nshort",
    # A corporate action (#75).
    "CH": "Old code", "CI": "Trade qty\nchange", "CJ": "Shares\ngiven up", "CK": "Old code\nchange",
    "CL": "Kept on\nold code", "CM": "Kept\nlog", "CN": "All cost\nmoved",
    "CO": "Trade\nweighted", "CP": "Trade\nweighted (¤)",
    "CQ": "Old code\ncost change", "CR": "Old code\ncost change (¤)",
    "CS": "Left out:\nquantity",
    "CT": "No amount,\nearlier check", "CU": "Rate that day",
    "CV": "Money in or out\n(its currency)",
}  # fmt: skip
HOLDINGS_CALC_HEADS: dict[str, str] = {
    "A": "Code", "B": "Name", "C": "Currency", "D": "Asset class", "E": "Manual price",
    "F": "Quantity", "G": "Average price", "H": "Price", "I": "Today", "J": "52-week position",
    "K": "Cost", "L": "Value", "M": "Gain", "N": "Return", "O": "Rate", "P": "Cost\n(¤)",
    "Q": "Value\n(¤)", "R": "Gain\n(¤)", "S": "Return\n(¤)",
    "U": "Weight", "W": "Today\n(¤)", "X": "Realized gain\n(¤)", "Y": "Dividends\n(¤)",
    "Z": "Total gain\n(¤)", "AB": "Value\nrank", "AC": "52-week low", "AD": "52-week high",
    "AE": "Quote code", "AF": "Live price", "AG": "Saved price\n(script)",
    "AH": "Saved on\n(script)", "AI": "Saved code\n(script)", "AJ": "Saved price\nin use",
    "AL": "Dividends\nlast 12 months", "AM": "Dividend rank", "AN": "Total gain rank",
    "AO": "Held order", "AP": "Sold-out order", "AQ": "Google Finance\nname",
    "AR": "Google Finance\ncurrency", "AS": "Name written", "AT": "Class written",
    "AU": "Currency written", "AV": "Settings\nrow", "AW": "Target weight",
    "AX": "Currency\nbefore old", "AY": "No quote\n(read by the app)", "BA": "Row number",
}  # fmt: skip
CURRENCY_CALC: dict[str, str] = {
    "title": "Currency calc",
    "sub": "Adds up stocks and cash per currency and values them in the base currency. "
    "Nothing here is edited.",
    "total": "Total",
    "top_foreign": "Largest foreign",
    "chosen_foreign": "Chosen foreign (else the largest)",
    "view_rate": "Rate for the other-currency view",
}
CURRENCY_CALC_HEADS: dict[str, str] = {
    "A": "Currency", "B": "Stocks", "C": "Cash", "D": "Total", "E": "Rate (¤)",
    "F": "Value in ¤", "H": "Weight", "J": "Cash\nFX gain",
    "L": "¤ assets", "M": "Foreign assets", "N": "Foreign bought", "O": "¤ spent",
    "P": "Average buy rate", "Q": "Foreign sold", "R": "¤ received",
    "S": "Average sell rate", "T": "Realized FX gain", "U": "Rate now",
    "V": "Now vs\nbuy rate", "W": "Live rate", "X": "Saved rate\n(script)",
    "Y": "Saved currency\n(script)", "Z": "Rate through\nthe dollar",
    "AA": "Last exchange\nrate", "AB": "Exchange date\nused",
    "AC": "Day of saved\nrate (script)", "AD": "Day of the\nsaved rate used",
    "AE": "Saved rate used,\nday unknown", "AF": "Shown order\n(base, then largest)",
}  # fmt: skip
PAST_RATES: dict[str, str] = {
    "title": "Past rates",
    "sub": "The rate of each currency in the base currency, one row a day from around the first "
    "trade to today. Nothing here is edited.",
    "h_day": "Date",
    "h_rate": "Rate (¤)",
    "end": "The rates fill the rows above this one.",
}
PAST_CLOSES: dict[str, str] = {
    "title": "Past closes",
    "sub": "The close of each ticker, one row a day from the date in A3 to today, for the first "
    "100 in column A. Nothing here is edited.",
    "h_code": "Ticker\n(held now first)",
    "h_start": "Closes start",
    "h_day": "Date",
    "h_close": "Close\n(its currency)",
    "end": "The closes fill the rows above this one.",
}
DAILY_ASSETS: dict[str, str] = {
    "title": "Daily assets",
    "sub": "Total assets, one row a day: the trades up to that day at its closes and rates. The "
    "last row is today, at the quotes and rates of now. It can differ from the total on "
    "the dashboard: a ticker with no past close counts at cost (the Valued by hand column), and a "
    "manual price with no Price date is not used. A3 counts the days. Nothing here is edited.",
    "h_day": "Date",
    "h_total": "Total assets (¤)",
    "h_net_in": "Money put in (¤)",
    "h_by_hand": "Valued by hand (¤)",
    "h_beyond": "Tickers past\nthe 100 (¤)",
    "h_rate": "Rate (¤)",
    "h_cash": "Cash (¤)",
    "h_quoted": "At the close (¤)",
    "h_hand": "At a typed price\nor at cost (¤)",
    "h_put_in": "Put in on\nthe day (¤)",
    "h_taken_out": "Taken out on\nthe day (¤)",
    "h_return": "Daily return",
    "h_index": "Cumulative index",
    "h_peak": "Index peak",
    "h_drawdown": "Drawdown",
    "end": "The days fill the rows above this one.",
}
WEEKLY_ASSETS: dict[str, str] = {
    "title": "Weekly assets",
    "sub": "One row a week of the daily assets: each Sunday, and the last row, today. The app "
    "and the charts read it. Nothing here is edited.",
    "end": "The weeks fill the rows above this one.",
    "h_label": "Chart date label",
}
WEEKLY_BENCH: dict[str, str] = {
    "title": "Weekly benchmark",
    "sub": "The chosen benchmark on the weeks of the weekly assets, beside the time-weighted "
    "return. Both are counted from the same day: the later of the first trade day and five "
    "years ago. Nothing here is edited.",
    "h_close": "Benchmark close",
    "h_bench": "Benchmark since start",
    "h_mine": "Mine since start",
    "h_label": "Chart date label",
    "h_day": "Date",
    "h_price": "Index value",
    "h_rate": "Rate",
    "h_stat": "Statistic",
    "h_portfolio": "Mine",
    "h_benchmark": "Benchmark",
    "h_difference": "Difference",
    "s_cagr": "CAGR",
    "s_max_drawdown": "Max drawdown",
    "s_drawdown": "Drawdown now",
    "s_volatility": "Volatility",
    "s_sharpe": "Sharpe",
    "s_worst_month": "Worst month",
    "s_up_months": "Months up",
    "s_return": "Total return",
    "end": "The histories of the index and the rate fill the rows above this one.",
}
SHORT: dict[str, str] = {
    "dash": "More was sold than bought of some tickers: ",
    "dash_end": ". Check the input sheet for a missing buy row of each.  ",
    "more": " and ",
    "more_end": " more",
    "view": "Quantity below zero, so not in the table below or the count of holdings: ",
    "view_end": ". Check the input sheet for a missing buy row of each.",
    "unknown": "Left out of the totals, currency unknown: ",
    # Shortened so three long codes and "and 99 more" fit the dashboard's line alone (#365).
    "unknown_end": " (their cash too). Type the currency on the input sheet.  ",
    "at_cost": "At cost, with no price, in Assets over time (100 codes at most are priced): ",
    "at_cost_end": ".  ",
}
LISTS: dict[str, str] = {
    "title": "Rates and lists",
    "sub": "Values the other sheets share. Nothing here is edited.",
    "h_currency": "Currency\n(drop-down)",
    "h_account": "Account\n(from trades)",
    "h_kind": "Type\n(as typed)",
    "h_code": "Code",
    "h_class": "Asset class\n(from holdings)",
    "h_option": "Chart option",
    "h_value": "Value",
    "h_rank": "Rank",
    "h_rank_row": "Holding calc\nrow",
    "h_month": "Month",
    "h_in": "Money in",
    "h_realized": "Realized gain",
    "h_income": "Dividends and interest",
    "h_year": "Year",
    "h_class_share": "Share by class\n(largest first, cash too)",
    "h_class_chart": "Class doughnut\n(as numbers)",
    "h_signal_short": "Watch signals\n(short lines)",
    "h_signals": "Watch signals",
    "h_parts": "Where the gain came from",
    "h_part_share": "Where the gain came from\n(share)",
    "return_rate": "Return rate (gain / money in)",
    "made": "Made (total assets - money in, ¤)",
    "today_change": "Change today (¤)",
    "today_change_rate": "Change today, rate (stocks only)",
    "track_cash": "Track cash",
    "total": "Total assets (¤)",
    "net_in": "Money in (net deposits, ¤)",
    "xirr": "Annualized return (XIRR)",
    "sp500": "S&P 500, same period",
    "kospi": "KOSPI, same period",
    "bench": "Chosen index, same period",
    "bench_name": "Name of the chosen index",
    "bench_cur": "Currency of the chosen index",
    "bench_fx": "Change in the rate of that currency (today / first trade day)",
    "bench_note": "How the number of the chosen index is shown",
    "note_own_pre": "in ",
    "note_own_post": "",
    "note_conv_pre": "in ",  # the number's currency either way; "converted to" was cut off (#407)
    "note_conv_post": "",
    "note_unknown": "currency?",
    "note_no_close": "no past close",
    "note_no_price": "no price now",
    "from_peak": "From peak (last 5 years)",
    "first_day": "First trade",
    "twr": "Time-weighted return (last 5 years)",
    "max_drawdown": "Max drawdown (last 5 years)",
    "h_record": "Old asset record",
    "warnings": "Dashboard warnings, all (below: each kind)",
}

INPUT: dict[str, str] = {
    "title": "Input",
    "sub": "Type trades here. Pick a type: its cells get colour. Sort or filter by the "
    "heading buttons. Settings: the next tab.",
    "trades": "① Trades (one per row, in any order)",
    "check": "Auto · do not type or paste",
    "blocked": "Blocked automatic columns: ",
    "blocked_end": ". Clear the cells below row 4 in each.",
    "hidden_col": "(hidden)",
    "rows_note": "Need more rows? Right-click row {last} → Insert 1 row above "
    "(formats and checks follow)",
    "unknown_kind": "Unknown type: use the list",
    "kind_warning": "Not a type on the list: pick one from it. An unknown word gets a note "
    "in the check column.",
    "unrated": "No rate: check Currency",
    # A minor unit in the Currency cell (#93), around the unit and its major currency:
    # `GBX: use GBP, amount in GBP`.
    "minor_a": ": use ",
    "minor_b": ", amount in ",
    "minor_c": "",
    "need_date": "Date needed",
    "bare_code_start": "Type ",
    "bare_code_end": " (or KOSDAQ:)",
    "need_code": "Code needed",
    "need_currency": "Currency unknown: type it",
    "fx_currency": "Code: the currency, 3 letters",
    "fx_base": " is the base: not foreign",
    "same_code": "Code = Currency: fix one",
    "mixed_start": "Counted in ",  # `Counted in GBP (other row)` (#293)
    "mixed_end": " (other row)",
    "guessed": "Currency guessed: ",
    "need_qty": "Quantity needed",
    "no_code": "Leave the code empty",
    "no_cur": "Leave the currency empty",
    "no_qty": "Leave the quantity empty",
    "no_amount": "Leave the amount empty",
    "no_fee": "Leave fees and tax empty",
    "no_to": "Leave To account empty",
    "need_amount": "Amount needed",
    "short": "Not enough held",
    "need_account": "Account needed",
    "need_to": "To account needed",
    "same_to": "Same account: pick another",
    "moved_short": "Not enough in account",
    "sold_short": "Not enough in account",
    "new_to": "New account",
    "need_old": "Old code needed (Currency)",
    "same_old": "New code = old code",
    "need_given": "Shares given needed (Amount)",
    "need_ratio": "Ratio needed (Amount)",
    "bad_ratio": "Ratio: above 0, up to 100%",
    "old_not_held": "Old code not in account",
    "fraction_start": "",
    "fraction_end": " share: Sell if paid",
    "at_today": "At the rate today: none held",
    "same_day": "Same-day buy & sell: buy first",
    "dup_id": "Duplicate ID: app renews",  # two rows share a hidden ID (#70), a grey note
    # The same, on a row below the trades block, where the app writes nothing (#385).
    "dup_id_below": "Duplicate ID: move into block",
    "bad_order": "Order: a whole number 1 to 99",
    "order_error": "Order within a day: a whole number from 1 to 99",
    # "480 USD more than held was sold: …": the amount and currency come first.
    # Short enough for the Check column (#109); what to do is in the guide.
    "over_start": "Over held by ",
    "over_withdrawn": "",
    "over_sold": "",
    "over_changed": "",
    "dated_end": " at the rate that day",
    "converted_end": " at the rate today",
    "retry": "Please type it again",
    "date_error": "Write the date like 2026-01-05.",
    "number_error": "Write a number of 0 or more.",
    "tickers": "② Code settings (only if you want: type a code and fill only the cells you need)",
    "found": "Codes in your trades (automatic)",
    "no_quote": "No price: type a manual price",
    "not_traded": "Not in trades",
    "twice": "Same code twice",
    "price_date_typed": "Price is a date",
    "settings": "③ Target assets, new money (optional)",
    "goal": "Target assets (¤)",
    "contribution": "New money (¤)",
    "save_rates": "Save rates: the app keeps the last exchange rates Google gave in this "
    "sheet. false stops it",
    "risk_free": "Risk-free rate, yearly, for Sharpe. The benchmark has no dividends",
    "risk_free_wrong": "Type a number from -100% to 100% (for example 3%)",
    "settings_title": "Settings",
    "settings_sub": "② Code settings and ③ target assets and new money, only if you want. "
    "Trades go on the Input sheet.",
}
INPUT_TRADE_HEADS: tuple[str, ...] = (
    "Date", "Order", "Account", "ID", "Type", "Code\n(exchange:\nthe currency)",
    "Currency\n(of the money;\nmergers etc.:\nold stock)", "Quantity\n(exchange:\nforeign amount)",
    "Amount\n(buy, sell: before\nfees and tax;\nmergers etc.:\nshares, ratio)", "Fees and tax",
    "To account\n(Transfer)", "Note", "Check", "What to type", "Name",
    "Price per unit\n(automatic)", "Settled\n(¤)", "Realized gain\n(¤)", "Check code",
)  # fmt: skip
INPUT_TICKER_HEADS: tuple[str, ...] = (
    "Code", "Name\n(to change it)", "Asset class\n(to change it)", "Target weight\n(optional)",
    "Manual price\n(when no quote)", "Price date\n(manual price)", "Check",
)  # fmt: skip
INPUT_FOUND_HEADS: tuple[str, ...] = ("Code", "Check")
INPUT_SETTINGS_HEADS: tuple[str, ...] = ("Item", "Value")

CHECK: dict[str, str] = {
    "title": "Check",
    "sub": "Compares the example trades, worked out separately in Python, with the values of "
    "the sheet formulas. Every item should say Match. Changing the example trades makes them "
    "differ.",
    "match": "Match",
    "differ": "Differs",
    "missing": "Missing",
    "all_match": "All match ({n})",
    "some_differ": "Items that differ: ",
    "count": "",
    "net_in": "Money in (¤)",
    "realized": "Realized gain, total (¤)",
    "income": "Dividends and interest, total (¤)",
    "tax": "Tax withheld, total (¤)",
    "fx_gain": "Realized FX gain, total (¤)",
    "cash": "Cash {cur}",
    "fx_cost": "Foreign cash cost {cur} (¤)",
    "qty": "{code} quantity",
    "cost": "{code} cost",
    "cost_krw": "{code} cost (¤)",
    "account_qty": "{account} {code} quantity",
    "moved_cost": "Cost transferred, total (¤)",
}
CHECK_HEADS: tuple[str, ...] = ("Item", "Worked out separately", "Sheet value", "Verdict")

#: Sentence pieces are joined by formulas: "Cash is " & amount & " KRW, " & share & is.
#: `¤` names the base (`labels.BASE_MARK`).
DASHBOARD: dict[str, str] = {
    "wrong_qty": "Left out of the totals, wrong quantity: ",
    "wrong_qty_end": " Buy/Sell row(s) (their cash movements too). Fix the rows marked "
    "Quantity needed on the input sheet.  ",
    "no_amount": "Short in the totals, no amount: ",
    "no_amount_end": " row(s). Fill in the rows marked Amount needed on the input sheet.  ",
    "no_price": "No price for ",
    "no_price_end": " code(s), so the total is too low. See the check column of ② on the "
    "Settings sheet.  ",
    "no_rate": "No rate for a currency: see 'A rate shows 0' on the Guide sheet.  ",
    # "Not in the total assets (12 currencies at most are counted): SEK, DKK.  " (#259)
    "uncounted": "Not in the total assets (12 currencies at most are counted): ",
    "uncounted_end": ".  ",
    "trade_rate": "Could not fetch ",
    "trade_rate_mid": "; using the rate of the ",
    "trade_rate_end": " exchange.  ",
    # "Could not fetch GBP; using the rate saved on 2026-12-01." (#130)
    "saved_rate": "Could not fetch ",
    "saved_rate_mid": "; using the rate saved on ",
    "saved_rate_end": ".  ",
    "saved_rate_unknown": "; using the saved rate (day unknown).  ",
    "saved": "Saved prices are used instead of live ones for ",
    "saved_end": " code(s).",
    # "2 warnings · Left out of …": the count before the first warning (#342); with
    # "(below)" the longest first warning ran past O, so the pointer is dropped.
    "more_warnings": "",
    "more_warnings_end": " warnings · ",
    "all_warnings": "All warnings",
    "band": "My assets",
    "total": "Total assets (¤)",
    "base_is": "Base currency ",
    "net_in": "Money in",
    "net_in_cash": "Deposits - withdrawals",
    "net_in_stock": "Buys - sells - income",
    "made": "Gain",
    "made_fmt": '"Return "+0.0%;"Return "-0.0%;"Return 0.0%"',
    "today": "Today",
    "today_fmt": '"Stocks "+0.00%;"Stocks "-0.00%;"Stocks 0.00%"',
    "xirr": "Annualized return",
    "xirr_sub": "Weighs deposit timing",
    "xirr_short": "<1 year: not annualized",
    "versus": "Versus benchmark",
    "since_none": "Cumulative return to today",
    "since_pre": "Cumulative return since ",
    "since_post": "",
    "mine": "Portfolio",
    "bench": "Benchmark",
    "diff": "Difference",
    "metric": "Measure",
    "st_cagr": "CAGR",
    "st_cagr_sub": "Yearly, flows left out",
    "st_mdd": "Max drawdown",
    "st_mdd_sub": "Deepest fall from peak",
    "st_dd": "Current drawdown",
    "st_dd_sub": "Below the peak now",
    "st_vol": "Volatility",
    "st_vol_sub": "Swing over a year",
    "st_sharpe": "Sharpe",
    "st_sharpe_sub": "Extra return per swing",
    "st_worst": "Worst month",
    "st_worst_sub": "Biggest monthly loss",
    "st_up": "Up months",
    "st_up_sub": "Months that gained",
    "rf_pre": "Risk-free rate for Sharpe ",
    "rf_post": ", set in Settings",
    "rf_none": "The risk-free rate for Sharpe is set in Settings",
    "price_only": "Benchmark leaves dividends out",
    "goal": "Target assets",
    "goal_unset": "Set in Settings ③",
    "reached": "Reached ",
    "trend": "Assets over time",
    "trend_wait": "Assets over time (day after the first trade)",
    "watch": "Worth a look now",
    "view_off": "Another currency",
    # "Total assets (USD)": the band's labels name the picked currency (#501); with no rate for
    # it, "Total assets (KRW)  ·  no USD rate, shown in KRW".
    "total_name": "Total assets",
    "view_none_pre": "  ·  no ",
    "view_none_mid": " rate, shown in ",
    "view_none_end": "",
    "fx_choice": "Rate currency",
    "fx_auto": "Auto (largest foreign currency)",
    "warn": "Caution",
    "note": "Note",
    "good": "Good",
    "focus": "Focus",
    "focus_top": "The largest code is ",
    "focus_share": ", at ",
    "is": " of total assets.",
    "focus_over": "  One code is over 20%.",
    "focus_none": "No holdings yet. They fill in once trades are typed on the Input sheet.",
    "targets": "Targets",
    "targets_unset": "Type target weights to see which codes are off target (Settings sheet ②).",
    "targets_ok": "Every code is within its target range.",
    "targets_off": " code(s) off target. The furthest is ",
    "targets_end": ").  → Rebalance sheet",
    "cash": "Cash",
    "cash_untracked": "No deposits or exchanges typed, so only stocks are counted.",
    "cash_negative": " cash is below zero. Check for a missing deposit or exchange row.",
    "cash_is": "Cash is ",
    "cash_share": " ¤, ",
    "fx": "FX",
    "fx_share": "Foreign assets are ",
    "fx_rate": "  Avg buy {avg} {b} per {n} {a}, now {now} {b} (",
    "fx_end": ").  → Currencies sheet",
    "div": "Dividends",
    "div_year": "Dividends and interest this year: ",
    "div_12": " ¤; last 12 months: ",
    "div_end": " ¤.  → Dividends sheet",
    "drawdown": "Drawdown",
    "dd_wait": "Once trades are typed, this shows how far below the peak assets are.",
    "dd_peak": "Assets are at their 5-year peak (deposits and withdrawals left out).",
    "dd_below": "Assets are below their 5-year peak by ",
    "dd_end": " (deposits and withdrawals left out).",
    "dd_link": "  → Performance sheet",
    "short_focus_none": "No holdings",
    "short_targets_unset": "No targets set",
    "short_targets_ok": "All on target",
    "short_targets_off": " off target",
    "short_cash_untracked": "Cash not counted",
    "short_cash_negative": "Cash below 0",
    "short_cash": "Cash ",
    "short_fx": "Foreign ",
    "short_div": "This year ",
    "short_div_end": " ¤",
    "short_dd_wait": "Shows once trades are in",
    "short_dd_peak": "At the peak",
    "short_dd_below": "From peak ",
    "mix": "Classes and currencies",
    "top_class": "Largest class  ",
    "top_currency": "Largest currency  ",
    "others": "Rest",
    "largest": "Largest codes",
    "of_total": "share of total assets",
    "top_one": "Largest one",
    "top_three": "Largest three together",
    "map": "Map of today",
    "map_note": "stronger color, bigger move",
    "realized_map": "Realized gain by month",
    "unit_man": "in 10,000 {base}",
    "unit_k": "{base}  ·  K = 1,000",
    "parts": "Where the gain came from",
    "share_of_made": "% is the share of the gain",
    "flow": "Dividends and interest",
    "twelve": "Last 12 months",
    "monthly": "Monthly average",
    "unrealized": "Unrealized gain",
    "realized": "Realized gain",
    "income": "Dividends and interest",
    "fx_gain": "FX gain",
    "sum": "Total",
}
DIVIDENDS: dict[str, str] = {
    "bar": "DIVIDEND  Dividends and interest",
    "bar_right": "After tax, in ¤  ",
    "ytd": "Received this year",
    "ytd_sub": "Jan 1 to today",
    "ttm": "Last 12 months",
    "ttm_sub": "Likely next year",
    "monthly": "Monthly average",
    "monthly_sub": "12 months ÷ 12",
    "vs_last": "vs last year, YTD",
    "last_year": "Last yr ",
    "won": "",
    "yield": "Dividend yield",
    "yield_sub": "12 months ÷ value",
    "yield_cost": "Yield on cost",
    "yield_cost_sub": "12 months ÷ cost",
    "all": "Received so far",
    "times": " times",
    "tax": "Tax paid (total)",
    "tax_fmt": '0.0%" of the pre-tax amount"',
    "by_month": "Received by month  ·  the darker the cell, the more that month paid",
    "year": "Year",
    "month_fmt": '"M"0',
    "sum": "Total",
    "yoy": "vs last year",
    "trend": "Twelve months",
    "by_code": "Dividends by code  ·  a month cell is what that month paid in the last 12 months",
    "code": "Code",
    "all_short": "So far",
    "on_cost": "On cost",
    "on_value": "On\nvalue",
    "count": "Times\npaid",
    "last": "Last\npaid",
    "share": "12-month share",
    "helper_row": "Holding\nrow",
    "helper_code": "Code",
    "interest": "Interest (no code)",
    "footer": "Shows up to {n} codes, largest total first. Dividends are gathered from the rows "
    "of ① on the Input sheet whose type is Dividend (the amount received in Amount, the tax "
    "withheld in Fees and tax).",
}
PERFORMANCE: dict[str, str] = {
    "bar": "PERFORMANCE  Performance",
    "bar_right": "Money in against assets now  ",
    "net_in": "Money in",
    "since": " to today: ",
    "days": " days",
    "now": "Assets now",
    "base_is": "Base currency ",
    "made": "Gain",
    "made_fmt": '"Return "+0.0%;"Return "-0.0%;"Return 0.0%"',
    "xirr": "Annualized return",
    "xirr_sub": "Weighs deposit timing",
    "xirr_short": "<1 year: not annualized",
    "twr": "Time-weighted return",
    "twr_sub": "Last 5 years, daily",
    "bench": "Index, same period",
    "from_peak": "From peak",
    "mdd_wait": "Shown once trades exist",
    "mdd": "Max drawdown ",
    "parts": "Where the gain came from",
    "charts": "Asset charts  ·  shown from the day after the first trade",
    "item": "Item",
    "amount": "Amount (¤)",
    "share": "Share",
    "loss": "Loss",
    "gain": "Gain",
    "unrealized": "Unrealized gain (codes held)",
    "realized": "Realized gain (codes sold)",
    "income": "Dividends and interest",
    "fx_gain": "FX gain (realized + FX cash)",
    "sum": "Total",
    "total_chart": "Total assets",
    "drawdown_chart": "Drawdown (how far below the peak)",
    "by_year": "By year  ·  from trades (¤)",
    "year": "Year",
    "all_time": "All time",
    "by_account": "By account  ·  the accounts typed in trades appear here (¤)",
    "account": "Account",
    "best": "Best codes  ·  unrealized + realized + dividends",
    "worst": "Weakest codes, losing codes",
    "code": "Code",
    "total_pl": "Total gain (¤)",
    "history": "Assets over time  ·  one row a day, from trades and past prices and rates",
    "history_note": "Valued by hand is the share at a typed price or at cost. A manual price "
    "counts from the price date typed for it on the Settings sheet. The top row is today and may "
    "differ from Assets now on the card. A day with total assets below 0 means a trade is missing, "
    "so the daily return is 0 that day and the next.",
}
PERFORMANCE_FLOWS: tuple[str, ...] = (
    "Money in (deposits - withdrawals)", "Buys", "Sells", "Realized gain",
    "Dividends and interest", "Realized FX gain",
)  # fmt: skip
PERFORMANCE_HISTORY_HEADS: dict[str, str] = {
    "B": "Date", "C": "Total assets (¤)", "D": "Money in (¤)", "E": "Gain (¤)",
    "F": "Daily return", "G": "Cumulative index", "H": "Index peak", "I": "Drawdown",
    "J": "Valued by hand",
}  # fmt: skip

HOLDINGS_VIEW: dict[str, str] = {
    "bar": "HOLDINGS  Codes held",
    "bar_right": "Largest value first  ",
    "total": "Total · ",
    "total_end": " codes",
    "total_end_one": " code",
    "helper": "Row",
    "manual": "Manual price",
    "saved": "Saved price",
    "held_note": "Shows up to {n} codes. Average cost and price are in the currency of the code; "
    "value and gain are in ¤ (FX moves included).",
    "closed": "Sold out",
    "closed_note": " Sold out: codes traded but no longer held.",
}
HOLDINGS_VIEW_HEADS: dict[str, str] = {
    "B": "Code", "C": "Value (¤)", "D": "Return", "E": "Gain (¤)", "F": "Today",
    "G": "Share", "H": "Gain bar", "I": "52-week\nlow → high", "J": "Last 3 months",
    "K": "Class · currency", "L": "Quantity", "M": "Average cost", "N": "Cost (¤)",
    "O": "Price", "P": "By account",
}  # fmt: skip
HOLDINGS_VIEW_CLOSED_HEADS: dict[str, str] = {
    "B": "Code", "C": "Total", "E": "Realized", "F": "Dividends",
}  # fmt: skip

CURRENCY_VIEW: dict[str, str] = {
    "bar": "CURRENCY  Currencies and exchanges",
    "bar_right": "Each currency in the base currency  ",
    "total": "Total assets (¤)",
    "total_sub": "Stocks + cash",
    "base": "Base currency",
    "base_sub": "Fixed when built",
    "krw": "¤ assets",
    "foreign": "Foreign assets",
    "won": " ¤",
    "rate_now": "Rate now",
    "rate_sub": "Google Finance rate",
    "avg": "Average exchange rate",
    "rate_now_at": "Now · ",
    "avg_at": "Avg · ",
    "pair": "{b} per {n} {a}",
    "no_fx": "No exchanges yet",
    "avg_fmt": '"Now "+0.0%;"Now "-0.0%;"Now the same"',
    "fx_gain": "FX gain: realized + cash",
    "fx_gain_sub": "Made by rate moves",
    "negative": "Cash in a currency is below zero. Check the Input sheet for a missing deposit or "
    "exchange.",
    "by_currency": "Assets by currency  ·  stocks + cash",
    "sum": "Total",
    "other": "Other · {codes}",
    "other_many": "Other · {n} currencies",
    "exchanges": "Exchanges  ·  what each currency was bought and sold at",
    "exchanges_note": "Realized FX gain is taken only when foreign cash is sold for ¤, "
    "against its average cost so far; a stock bought with it carries that cost. Cash gain "
    "values the foreign cash left at the rate today.",
    "trend": "Rates  ·  last 3 months  ·  shown the way that is 1 or more",
    "trend_per_100": ", KRW per 100 JPY",
    "trade_rate": " exch. rate",  # short enough for the rate card's sub line
}
CURRENCY_VIEW_HEADS: dict[str, str] = {
    "B": "Currency", "C:D": "Stocks (in it)", "E:F": "Cash (in it)", "G": "Rate (≥ 1)",
    "H:I": "In ¤", "J": "Share", "K:N": "",
}  # fmt: skip
CURRENCY_VIEW_FX_HEADS: dict[str, str] = {
    "B": "Currency", "C": "Bought", "D": "¤ spent", "E": "Avg buy\nrate (≥ 1)", "F": "Sold",
    "G": "¤ got", "H": "Avg sell\nrate (≥ 1)", "I": "Rate now\n(≥ 1)",
    "J": "Now vs\nbuy rate", "K": "Realized\ngain (¤)", "L": "Foreign\ncash left",
    "M": "Cash\ngain (¤)", "N": "",
}  # fmt: skip
CURRENCY_VIEW_TREND_HEADS: dict[str, str] = {
    "B": "Currency", "C:D": "Now", "E": "vs 3 months ago", "F:N": "Trend",
}  # fmt: skip

REBALANCE: dict[str, str] = {
    "bar": "REBALANCE  Rebalance",
    "bar_right": "Targets go in Settings ②, new money in ③  ",
    "target_sum": "Targets, total",
    "over_100": "Over 100%",
    "left": "Left over (cash target)",
    "left_sub": "Untargeted is cash",
    "cash_now": "Cash share now",
    "cash_now_sub": "Of total assets",
    "furthest": "Furthest off",
    "furthest_fmt": '"Off target "+0.0%;"Off target "-0.0%',
    "to_buy": "To buy, to rebalance",
    "to_sell": "To sell ",
    "new_money": "New money this time",
    "new_money_none": "Type it in Settings ③",
    "new_money_use": "For new-money buys",
    "tolerance": "Tolerance",
    "tolerance_sub": "Within it, keep",
    "by_class": "By asset class  ·  now and target",
    "cash": "Cash",
    "keep": "Keep",
    "short": "Under",
    "over": "Over",
    "by_code": "By code  ·  rebalance by selling and buying, or with new money only",
    "buy": "Buy",
    "sell": "Sell",
    "left_out": " code(s) held or given a target are not in the table; the totals above count "
    "them. ",
    "footer": "Shows up to {n} codes held now or given a target, in trade order. Sell and buy: "
    "at total assets now. "
    "New money only: shared among codes under target, by what each lacks.",
}
REBALANCE_CLASS_HEADS: dict[str, str] = {
    "B": "Asset class", "C": "Share now", "D": "Target", "E": "Gap", "F:I": "Now",
    "J:M": "Target", "N": "Verdict",
}  # fmt: skip
REBALANCE_CODE_HEADS: dict[str, str] = {
    "B": "Code", "C": "Asset class", "D": "Value\n(¤)", "E": "Share now",
    "F": "Target", "G": "Now", "H": "Target", "I": "Gap", "J": "Verdict",
    "K": "To trade\n(¤)", "L": "Quantity", "M": "New money\nbuy (¤)",
    "N": "Quantity\nto buy",
}  # fmt: skip

#: A stock in the base currency is "Domestic" in every base, the won's included (#47):
#: the base currency is all the sheet knows of where a stock is listed.
ASSET_CLASSES: dict[str, str] = {
    "home_stocks": "Domestic stocks",
    "foreign_stocks": "Foreign stocks",
    "etf": "ETF",
    "bonds": "Bonds",
    "options": "Options",
    "other": "Other",
}
