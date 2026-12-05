"""The English words, one table per Korean table in `labels`, with the same keys.

A table not here yet is still Korean in an English build; the build stops when
a table here has a key more or less than its Korean one (#36). The keys are the
internal ids as text, so that this module needs nothing from `labels`.
"""

from __future__ import annotations

from ..trades import Kind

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
}
FIELD_NAMES: dict[str, str] = {
    "code": "Code", "currency": "Currency", "quantity": "Quantity", "amount": "Amount",
    "fee": "Fees and tax",
}  # fmt: skip
FIELD_HELP: dict[Kind, tuple[tuple[str, str], ...]] = {
    Kind.DEPOSIT: (("amount", "money in"), ("currency", "blank = base")),
    Kind.WITHDRAWAL: (("amount", "money out"), ("currency", "blank = base")),
    Kind.BUY: (("quantity", "shares"), ("amount", "total before fees")),
    Kind.SELL: (("quantity", "shares"), ("amount", "total before fees and tax")),
    Kind.DIVIDEND: (("amount", "before tax"), ("fee", "tax withheld")),
    Kind.INTEREST: (("amount", "before tax"), ("fee", "tax withheld")),
    Kind.FX_BUY: (("code", "currency bought"), ("quantity", "how much"), ("amount", "paid")),
    Kind.FX_SELL: (("code", "currency sold"), ("quantity", "how much"), ("amount", "received")),
    Kind.SPLIT: (("quantity", "shares added (below 0 for a reverse split)"),),
}
#: English words a person may still type for a type besides its name: a renamed
#: type's old English name goes here.
KIND_OLD_NAMES: dict[Kind, tuple[str, ...]] = {}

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
    "AK": "Converted by\nearlier buys", "AL": "Converted at\nthe rate today",
    "AM": "Tax withheld\n(¤)", "AN": "Month (number)", "AO": "Date\nfor returns",
    "AP": "Holdings order\n(date, no., type, row)", "AQ": "Year", "AR": "FX cost added",
    "AS": "FX ratio log", "AT": "FX all spent",
    "AU": "FX log sum", "AV": "FX round", "AW": "FX weighted cost",
    "AX": "FX cost\n(¤, before)", "AY": "Quantity change", "AZ": "Held\n(before)",
    "BA": "Ratio kept", "BB": "Ratio log", "BC": "All sold", "BD": "Log sum", "BE": "Round",
    "BF": "Weighted cost", "BG": "Weighted cost\n(¤)", "BH": "Cost\n(before)",
    "BI": "Cost\n(¤, before)", "BJ": "Cost change", "BK": "Cost change\n(¤)",
    "BL": "FX cost change\n(¤)", "BM": "Same-day\nbuy & sell note",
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
    "AU": "Currency written", "AV": "Settings\nrow", "AW": "Target weight", "BA": "Row number",
}  # fmt: skip
CURRENCY_CALC: dict[str, str] = {
    "title": "Currency calc",
    "sub": "Adds up stocks and cash per currency and values them in the base currency. "
    "Nothing here is edited.",
    "total": "Total",
    "top_foreign": "Largest foreign",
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
}  # fmt: skip
SHORT: dict[str, str] = {
    "dash": "More was sold than bought of some tickers: ",
    "dash_end": ". Check the input sheet for a missing buy row of each.  ",
    "more": " and ",
    "more_end": " more",
    "view": "Quantity below zero, so not in the table below or the count of holdings: ",
    "view_end": ". Check the input sheet for a missing buy row of each.",
    "unknown": "Left out of the totals, currency unknown: ",
    "unknown_end": " (their cash movements too). Type the currency on one row of each on the "
    "input sheet.  ",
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
    "track_cash": "Track cash",
    "total": "Total assets (¤)",
    "net_in": "Money in (net deposits, ¤)",
    "xirr": "Annualized return (XIRR)",
    "sp500": "S&P 500, same period",
    "kospi": "KOSPI, same period",
    "from_peak": "From peak (records)",
    "first_day": "First trade",
    "twr": "Time-weighted return (records)",
    "max_drawdown": "Max drawdown (records)",
}

INPUT: dict[str, str] = {
    "title": "Input",
    "sub": "Type trades here. Pick a type: its cells get colour. Sort or filter by the "
    "heading buttons. Settings: the next tab.",
    "trades": "① Trades (one per row, in any order)",
    "check": "Automatic check",
    "rows_note": "Need more rows? Right-click row {last} → Insert 1 row below "
    "(formats and checks follow)",
    "unknown_kind": "Unknown type: use the list",
    "kind_warning": "Not a type on the list: pick one from it. An unknown word gets a note "
    "in the check column.",
    "currency_warning": "Not a currency on the list. Other currencies can be typed too.",
    "need_date": "Date needed",
    "bare_code_start": "Type ",
    "bare_code_end": " (or KOSDAQ:)",
    "need_code": "Code needed",
    "need_currency": "Currency unknown: type it",
    "fx_currency": "Code: the currency, 3 letters",
    "fx_base": " is the base: not foreign",
    "fx_between": "Foreign to foreign: not yet",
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
    "at_today": "At the rate today: none held",
    "same_day": "Same-day buy & sell: buy first",
    "bad_order": "Order: a whole number 1 to 99",
    "order_error": "Order within a day: a whole number from 1 to 99",
    # "480 USD more than held was sold: …": the amount and currency come first.
    # Short enough for the Check column (#109); what to do is in the guide.
    "over_start": "Over held by ",
    "over_withdrawn": "",
    "over_sold": "",
    "converted_end": " at the rate today",
    "retry": "Please type it again",
    "date_error": "Write the date like 2026-01-05.",
    "number_error": "Write a number of 0 or more.",
    "tickers": "② Code settings (only if you want: type a code and fill only the cells you need)",
    "found": "Codes in your trades (automatic)",
    "no_quote": "No price: type a manual price",
    "not_traded": "Code not in your trades",
    "twice": "Same code twice",
    "settings": "③ Target assets, new money (optional)",
    "goal": "Target assets (¤)",
    "contribution": "New money (¤)",
    "settings_title": "Settings",
    "settings_sub": "② Code settings and ③ target assets and new money, only if you want. "
    "Trades go on the Input sheet.",
}
INPUT_TRADE_HEADS: tuple[str, ...] = (
    "Date", "Order", "Account", "ID", "Type", "Code\n(exchange:\nthe currency)",
    "Currency\n(of the money)", "Quantity\n(exchange:\nforeign amount)",
    "Amount\n(buy, sell: total\nbefore fees)", "Fees and tax",
    "To account\n(transfer,\nnot yet)", "Note", "Name", "Price per unit\n(automatic)",
    "Settled\n(¤)", "Realized gain\n(¤)", "Check", "What to type",
)  # fmt: skip
INPUT_TICKER_HEADS: tuple[str, ...] = (
    "Code", "Name\n(to change it)", "Asset class\n(to change it)", "Target weight\n(optional)",
    "Manual price\n(when no quote)", "Check",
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
}
CHECK_HEADS: tuple[str, ...] = ("Item", "Worked out separately", "Sheet value", "Verdict")

#: Sentence pieces are joined by formulas: "Cash is " & amount & " KRW, " & share & is.
#: `¤` names the base (`labels.BASE_MARK`).
DASHBOARD: dict[str, str] = {
    "bar": "PORTFOLIO  My portfolio",
    "no_price": "No price for ",
    "no_price_end": " code(s), so the total is too low. See the check column of ② on the "
    "Settings sheet.  ",
    "no_rate": "No rate for a currency: see A rate shows 0 on the Guide sheet.  ",
    "trade_rate": "Could not fetch ",
    "trade_rate_mid": "; using the rate of the ",
    "trade_rate_end": " exchange.  ",
    "saved": "Saved prices are used instead of live ones for ",
    "saved_end": " code(s).",
    "market": "Market, last 3 months",
    "total": "Total assets (¤)",
    "base_is": "Base currency ",
    "net_in": "Money in",
    "net_in_cash": "Deposits - withdrawals",
    "net_in_stock": "Buys - sells - dividends",
    "made": "Gain",
    "made_fmt": '"Return "+0.0%;"Return "-0.0%;"Return 0.0%"',
    "today": "Today",
    "today_fmt": '"Stocks "+0.00%;"Stocks "-0.00%;"Stocks 0.00%"',
    "xirr": "Annualized return",
    "xirr_sub": "Weighs deposit timing",
    "sp500": "S&P 500, same period",
    "kospi": "KOSPI ",
    "now": "Assets now",
    "goal": "Target assets",
    "goal_unset": "Target assets (Settings ③)",
    "reached": "Reached ",
    "trend": "Assets over time",
    "trend_wait": "Assets over time (shown once 2 records exist)",
    "watch": "Worth a look now  ·  each sheet in one line",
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
    "fx_rate": "  Bought at {avg} {b} per {n} {a} on average, now {now} {b} (",
    "fx_end": ").  → Currencies sheet",
    "div": "Dividends",
    "div_year": "Dividends and interest this year: ",
    "div_12": " ¤; last 12 months: ",
    "div_end": " ¤.  → Dividends sheet",
    "drawdown": "Drawdown",
    "dd_wait": "Once asset records build up, this shows how far below the peak assets are "
    "(automatic recording, on the Guide sheet).",
    "dd_peak": "Assets are at their recorded high.",
    "dd_below": "Assets are below the recorded peak by ",
    "dd_end": ".",
    "dd_link": "  → Performance sheet",
    "classes": "Asset classes",
    "currencies": "Currencies",
    "largest": "Largest codes  ·  share of total assets",
    "map": "Map of today  ·  cell color is the move today",
    "movers": "Moves today  ·  top 3, bottom 3",
    "share": "Weight ",
    "parts": "Where the gain came from",
    "flow": "Flows  ·  last 12 months",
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
    "twr": "Time-weighted return",
    "twr_sub": "From asset records",
    "sp500": "S&P 500, same period",
    "kospi": "KOSPI ",
    "from_peak": "From peak",
    "mdd_wait": "Shown once records exist",
    "mdd": "Max drawdown ",
    "parts": "Where the gain came from",
    "charts": "Asset record charts  ·  shown once 2 or more records exist",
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
    "record": "Asset record  ·  one row a day; turn on automatic recording on the Guide sheet "
    "and it fills itself",
}
PERFORMANCE_FLOWS: tuple[str, ...] = (
    "Money in (deposits - withdrawals)", "Buys", "Sells", "Realized gain",
    "Dividends and interest", "Realized FX gain",
)  # fmt: skip
PERFORMANCE_RECORD_HEADS: dict[str, str] = {
    "B": "Date", "C": "Total assets (¤)", "D": "Money in (¤)", "E": "Gain (¤)",
    "F": "Period return", "G": "Cumulative index", "H": "Index peak", "I": "Drawdown",
    "J:N": "Note",
}  # fmt: skip

HOLDINGS_VIEW: dict[str, str] = {
    "bar": "HOLDINGS  Codes held",
    "bar_right": "Largest value first  ",
    "count": "Codes held",
    "count_sub": "Held right now",
    "value": "Stock value",
    "base_is": "Base currency ",
    "cost": "Cost",
    "cost_sub": "Of the codes held",
    "pl": "Unrealized gain",
    "pl_fmt": '"Return "+0.0%;"Return "-0.0%;"Return 0.0%"',
    "today": "Today",
    "today_sub": "Price moves today",
    "largest": "Largest code",
    "largest_fmt": '0.0%" of stocks"',
    "locked": "Locked in (to date)",
    "locked_sub": "Realized, div., interest",
    "held": "Codes held now",
    "helper": "Row",
    "held_note": "Shows up to {n} codes. Average cost and price are in the currency of the code; "
    "value and gain are in ¤ (FX moves included).",
    "closed": "Sold out  ·  codes traded but no longer held",
}
HOLDINGS_VIEW_HEADS: dict[str, str] = {
    "B": "Code", "C": "Class · currency", "D": "Quantity", "E": "Average cost", "F": "Price",
    "G": "Today", "H": "52-week\nlow → high", "I": "Value (¤)", "J": "Share",
    "K": "Gain (¤)", "L": "Return", "M": "Gain bar", "N": "Last 3 months",
}  # fmt: skip
HOLDINGS_VIEW_CLOSED_HEADS: dict[str, str] = {
    "B": "Code", "C:D": "Realized gain (¤)", "E:F": "Dividends (¤)", "G:H": "Total (¤)",
    "I:N": "",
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

GUIDE: dict[str, str] = {
    "bar": "GUIDE  How to use",
    "bar_right": "Trades go on the Input sheet, settings on Settings  ",
    "start": "Getting started",
    "example": "How to write it  ·  examples for ① on the Input sheet",
    "fields": "The cells each type takes",
    "sheets": "The question each sheet answers",
    "stuck": "When stuck",
    "how": "How it calculates",
    "empty": "Empty",
    "example_note": "Code: a US ticker alone (AAPL); elsewhere add the exchange (KRX:005930, "
    "KOSDAQ: for KOSDAQ). Rename a code in Settings ②.",
    "field_note": "Pick a type: its cells get colour. Anything missing shows in red in the "
    "Check column.",
    "amount_note": "Type amounts from the transaction history, not the order screen: the "
    "rate of an order can change when it settles the next business day.",
    "dividend_note": "If the broker shows only the amount after tax, type what you received "
    "plus the tax withheld in Amount, and the tax in Fees and tax. If you do not know the "
    "tax, type what you received and leave the tax empty: the totals are still right.",
}
GUIDE_GLANCE: tuple[tuple[str, str, bool], ...] = (
    ("This file", "Write each trade from your brokerage account on one row, and it works out "
     "what you hold now and what you have made.", False),
    ("Where to type", "Only the Input and Settings sheets, and only their blue cells. The other "
     "sheets are for reading.", False),
    ("Automatic", "Prices, rates, names, currencies, asset classes, accounts, average cost, "
     "gains, dividend totals, rebalancing.", False),
)  # fmt: skip
GUIDE_START: tuple[tuple[str, str, bool], ...] = (
    ("1", "On the first row of ① on the Input sheet, write the money you put in: type Deposit, "
     "the amount in Amount.", False),
    ("2", "One row per stock you bought: type Buy, code, quantity, the total before fees. Rows "
     "are calculated by date, in any order.", False),
    ("3", "", False),  # the base's own line, `GUIDE_FX_STEP`
    ("4", "Open the Dashboard sheet. When numbers show, you are done. Prices and rates come from "
     "Google Finance, up to 20 min late.", False),
    ("", "Once: set File > Settings > Time zone to where you live (in Korea, (GMT+09:00) Seoul). "
     "Otherwise today may show the wrong day.", True),
    ("5", "If you like, write codes and target weights in ② on the Settings sheet, and target "
     "assets and new money in ③. Optional.", False),
)  # fmt: skip
GUIDE_EXAMPLE_HEADS: tuple[str, ...] = (
    "What happened", "Date", "Account", "Type", "Code", "Currency", "Quantity", "Amount",
    "Fees and tax",
)  # fmt: skip
GUIDE_FX_STEP: dict[str, str] = {
    "KRW": "If you changed won into dollars, pick Buy currency: USD in Code, the dollars in "
    "Quantity, the won paid in Amount.",
    "USD": "If you changed dollars into euros, pick Buy currency: EUR in Code, the euros in "
    "Quantity, the dollars paid in Amount.",
    "JPY": "If you changed yen into dollars, pick Buy currency: USD in Code, the dollars in "
    "Quantity, the yen paid in Amount.",
    "EUR": "If you changed euros into dollars, pick Buy currency: USD in Code, the dollars in "
    "Quantity, the euros paid in Amount.",
}  # fmt: skip
_day, _acct = ("2026-01-05", "2026-01-06", "2026-01-07", "2026-01-08", "2026-04-15",
               "2026-05-20"), "General"  # fmt: skip
_apple = (
    ("Bought 3 Apple at 228.5 USD", _day[3], _acct, "Buy", "AAPL", "", "3", "685.5", "0.1"),
    ("Apple dividend, tax 0.12", _day[4], _acct, "Dividend", "AAPL", "", "", "0.78", "0.12"),
)  # fmt: skip
GUIDE_EXAMPLE_EXTRA: dict[str, str] = {
    "JPY": "Google gives no quote for Tokyo stocks (TYO:). Type their price by hand in Manual "
    "price, ② on the Settings sheet.",
}
GUIDE_EXAMPLES: tuple[tuple[str, tuple[tuple[str, ...], ...]], ...] = (
    ("KRW", (
        ("Put 10,000,000 KRW in", _day[0], _acct, "Deposit", "", "", "", "10,000,000", ""),
        ("Bought 10 Samsung at 71,000", _day[1], _acct, "Buy", "KRX:005930", "", "10", "710,000",
         "150"),
        ("Changed 1,000 USD at 1,450", _day[2], _acct, "Buy currency", "USD", "KRW", "1,000",
         "1,450,000", ""),
        *_apple,
        ("Sold 5 Samsung at 80,000", _day[5], _acct, "Sell", "KRX:005930", "", "5", "400,000",
         "920"),
    )),
    ("USD", (
        ("Put 10,000 USD in", _day[0], _acct, "Deposit", "", "", "", "10,000", ""),
        ("Bought 10 Apple at 228.5", _day[1], _acct, "Buy", "AAPL", "", "10", "2,285", "1"),
        ("Changed 1,150 USD to 1,000 EUR", _day[2], _acct, "Buy currency", "EUR", "USD",
         "1,000", "1,150", ""),
        ("Bought 4 SAP at 220 EUR", _day[3], _acct, "Buy", "ETR:SAP", "EUR", "4", "880", "2"),
        ("SAP dividend, tax 2", _day[4], _acct, "Dividend", "ETR:SAP", "", "", "8", "2"),
        ("Sold 5 Apple at 250", _day[5], _acct, "Sell", "AAPL", "", "5", "1,250", "1"),
    )),
    ("JPY", (
        ("Put 1,000,000 JPY in", _day[0], _acct, "Deposit", "", "", "", "1,000,000", ""),
        ("Bought 200 Toyota at 2,800", _day[1], _acct, "Buy", "TYO:7203", "", "200", "560,000",
         "500"),
        ("Changed 1,000 USD at 150", _day[2], _acct, "Buy currency", "USD", "JPY", "1,000",
         "150,000", ""),
        *_apple,
        ("Sold 100 Toyota at 3,000", _day[5], _acct, "Sell", "TYO:7203", "", "100", "300,000",
         "500"),
    )),
    ("EUR", (
        ("Put 10,000 EUR in", _day[0], _acct, "Deposit", "", "", "", "10,000", ""),
        ("Bought 10 SAP at 220", _day[1], _acct, "Buy", "ETR:SAP", "EUR", "10", "2,200", "5"),
        ("Changed 1,000 USD at 0.87", _day[2], _acct, "Buy currency", "USD", "EUR", "1,000", "870",
         ""),
        *_apple,
        ("Sold 5 SAP at 240", _day[5], _acct, "Sell", "ETR:SAP", "", "5", "1,200", "5"),
    )),
)  # fmt: skip
GUIDE_FIELD_HEADS: tuple[str, ...] = (
    "Type", "Code", "Currency", "Quantity", "Amount", "Fees and tax", "To account",
)  # fmt: skip
GUIDE_FIELD_ROWS: tuple[tuple[tuple[Kind, ...], tuple[str, ...]], ...] = (
    ((Kind.DEPOSIT, Kind.WITHDRAWAL),
     ("Empty", "If foreign", "Empty", "Amount", "Empty", "Empty")),
    ((Kind.BUY, Kind.SELL),
     ("Required", "Optional", "Shares", "Before fees", "Fees and tax", "Empty")),
    ((Kind.DIVIDEND,),
     ("Required", "Empty", "Empty", "Pre-tax amount", "Tax withheld", "Empty")),
    ((Kind.INTEREST,), ("Empty", "If foreign", "Empty", "Amount", "Tax withheld", "Empty")),
    ((Kind.FX_BUY,),
     ("Its code", "¤ or empty", "Amount bought", "¤ paid", "Fee (¤)", "Empty")),
    ((Kind.FX_SELL,),
     ("Its code", "¤ or empty", "Amount sold", "¤ received", "Fee (¤)", "Empty")),
    ((Kind.SPLIT,), ("Required", "Empty", "Shares added", "Empty", "Empty", "Empty")),
)  # fmt: skip
GUIDE_SHEETS: tuple[tuple[str, str], ...] = (
    ("Dashboard", "What are my assets worth, and how much have they grown over the money put in? "
     "How did today go?"),
    ("Input", "(where you type) ① trades."),
    ("Settings", "(where you type) ② code settings (target weight, manual price, name, asset "
     "class), ③ target assets, new money."),
    ("Holdings", "What do I hold, how much, and what is each code making?"),
    ("Currencies", "How much is in ¤ and how much in foreign currencies? Did my exchanges go "
     "well?"),
    ("Dividends", "How much do dividends pay a year, and which code pays in which month?"),
    ("Rebalance", "What to buy or sell, and how much, to reach the target weights?"),
    ("Performance", "Where did the gain come from, and did I beat the market? How was each year?"),
)  # fmt: skip
GUIDE_STUCK_HEADS: tuple[str, ...] = ("If this happens", "Do this")
GUIDE_STUCK_ROWS: tuple[tuple[str, str], ...] = (
    ("Red text in a Check cell", "It names what is missing, for example a quantity, an amount "
     "needed, or too few shares held."),
    ("A code shows a price of 0", "First check the exchange (KRX:, KOSDAQ: for KOSDAQ). Google "
     "gives no quote for Tokyo (TYO:), Shanghai (SHA:) or Singapore (SGX:) stocks. For those, or "
     "a code Google Finance does not know, give it a manual price in ② on the Settings sheet."),
    ("A name shows wrong", "Write the code in ② on the Settings sheet and the name you want in "
     "its Name cell."),
    ("An asset class is wrong", "Write the code in ② on the Settings sheet and pick its asset "
     "class. Left empty, it is guessed from the name and currency."),
    ("Cash shows below zero", "A deposit or an exchange is missing. To follow stocks only, write "
     "no deposits or exchanges at all."),
    ("Check says Over held by", "More was withdrawn or sold than held. Check for a missing "
     "Buy currency or deposit."),
    ("Check: at the rate today","A buy spent more than held: the rest is bought with "
     "the base currency at the rate today. Add the Buy currency row if you exchanged."),
    ("Check: Same-day buy & sell", "The day's buy was counted first. If the sale came first, "
     "unhide column B (right-click the A to C headings) and number that day's rows 1, 2, 3 …"),
    ("Check: Currency unknown", "Google Finance does not know this code's currency. Type it "
     "in the Currency cell of one row of the code (USD, say). Until then it is left out of "
     "totals."),
    ("Check: Code, … the base", "On a Buy or Sell currency row, Code takes the currency bought "
     "or sold, in three letters. The base currency is not foreign: do not type it there. "
     "Until then the row is left out of totals."),
    ("Check: Foreign to foreign", "A change between two foreign currencies is not calculated "
     "yet (#49): the row is left out of totals."),
    ("A rate shows 0", "Google has no rate for it, and no Buy or Sell currency row of it has "
     "an amount. Add the exchange you made: its rate is used."),
    ("I added an old trade", "It is recalculated by date. Code settings such as target weights "
     "stay with the code."),
    ("I want the trades by date", "Pick a sort on the Input sheet Date heading button. Rows "
     "move whole. A filter by value hides only trade rows."),
    ("Numbers do not change", "Prices and rates are up to 20 min late, and Google Finance "
     "sometimes gives no value for a while."),
    ("Today shows the wrong day", "The time zone is not where you live: set File > Settings > "
     "Time zone to where you live (in Korea, Seoul)."),
    ("One code shows on two rows", "It was written two ways (AAPL and NASDAQ:AAPL): always write "
     "a code the same way. 005930 and KRX:005930 are different codes too."),
    ("Rows in the old format", "Copy the trades into a new file. Buy and Sell: quantity "
     "times price in Amount, drop the rate. An exchange becomes Buy or Sell currency: the "
     "currency in Code, its amount in Quantity, quantity times rate in Amount."),
)  # fmt: skip
GUIDE_HOW: tuple[tuple[str, str], ...] = (
    ("Average cost", "Moving average, per code (not per account). Buy fees are added to the "
     "cost."),
    ("Realized gain", "What a sale brought, less its fees and tax and its average cost."),
    ("¤ and foreign","Average cost and price are in the currency of the code; value and gain in "
     "¤ (FX moves included)."),
    ("Foreign in ¤", "A foreign trade is valued at the average cost of its currency held; "
     "with none held, at today's rate, noted in grey."),
    ("FX gain", "Taken only when foreign cash is sold for ¤; a stock bought with it carries its "
     "cost. The foreign cash left is valued today."),
    ("Cash", "With any deposit or exchange, cash is counted too; with none, only stocks are."),
    ("Colors", "Up is green, down is red. Blue text cells are only on the Input and Settings "
     "sheets."),
    ("Limits", "Trade rows have no limit (Input is formatted to 2,000; add rows below). Up to 200 "
     "codes priced, 500 asset records."),
    ("Hidden sheets", "Trade calc, Holding calc, Currency calc and Rates and lists calculate. Open "
     "them from View > Hidden sheets."),
    ("Time zone", "Right after an import the time zone may not be where you live: set File > "
     "Settings > Time zone to where you live (in Korea, Seoul)."),
)  # fmt: skip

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
    "footer": "Shows up to {n} codes, in trade order. Sell and buy: at total assets now. "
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
