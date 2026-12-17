"""The guide sheet's English words, one table per Korean table in `labels_guide`.

`labels_en` imports them, so the build's key check and every reader find them there.
"""

from __future__ import annotations

from ..trades import Kind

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
    "between_note": "A change between two foreign currencies is one row too: the currency "
    "received in Code, the one given in Currency. The FX gain is booked once, when the money "
    "comes back to ¤.",
    "field_note": "Pick a type: its cells get colour. Anything missing shows in red in the "
    "Check column.",
    "colour_note": "What the colours mean: blue, fill it in; dark, you may fill it in; black, "
    "leave it empty. Amber is a needed cell still empty; red is a value where none belongs.",
    "amount_note": "Type amounts from the transaction history, not the order screen: the "
    "rate of an order can change when it settles the next business day.",
    "dividend_note": "If the broker shows only the amount after tax, type what you received "
    "plus the tax withheld in Amount, and the tax in Fees and tax. If you do not know the "
    "tax, type what you received and leave the tax empty: the totals are still right.",
    "roc_note": "A return of capital lowers the cost of the stock by the money received. Once the "
    "cost is 0, the rest is a realised gain. It is not a dividend.",
    "corp_numbers_note": "Copy the shares received from the history your broker gives, and the "
    "ratio from the document of the company: for a spin-off, line 15 of Form 8937 on the "
    "investor site of the company; for a demerger, the Decision on Company Split filing on "
    "DART, the Korean disclosure system (the last correction, if any). The shares received "
    "can differ from what the ratio gives (a share split at the same time, for one): write "
    "the number your broker shows.",
    "corp_account_note": "A merger or ticker change, a spin-off and a demerger apply only to "
    "the old shares in the account of the row. Several accounts: one row each. A merger that "
    "also pays cash is written as two rows, a Sell and a Buy.",
    "corp_cost_note": "The cost after a demerger is split by the ratio: it is for following "
    "the portfolio, not a tax figure.",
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
    ("2", "One row per stock you bought: type Buy, code, quantity, the total before fees and "
     "tax. Rows are calculated by date, in any order.", False),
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
               "2026-05-20", "2026-06-10", "2026-06-20", "2026-07-01", "2026-07-10",
               "2026-07-20", "2026-08-01", "2026-08-10"), "General"  # fmt: skip
_corporate = (
    ("Facebook's ticker became META", _day[10], _acct, "Merger", "META", "FB", "10", "10", ""),
    ("Got 25 GE Vernova from GE", _day[11], _acct, "Spin-off", "GEV", "GE", "25", "20.26%", ""),
    ("Got 44 LX Holdings from LG", _day[12], _acct, "Demerger", "KRX:383800", "KRX:003550",
     "44", "0.088", ""),
)  # fmt: skip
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
        ("Changed 300 USD to 261 EUR", _day[6], _acct, "Buy currency", "EUR", "USD", "261",
         "300", ""),
        ("Paid an account fee of 3,000 KRW", _day[7], _acct, "Fee", "", "", "", "3,000", ""),
        ("Received a return of capital of 5,000 KRW on Samsung", _day[8], _acct,
         "Return of capital", "KRX:005930", "", "", "5,000", ""),
        ("Moved 5 Samsung (To account: ISA)", _day[9], _acct, "Transfer", "KRX:005930", "", "5",
         "", ""),
        *_corporate,
    )),
    ("USD", (
        ("Put 10,000 USD in", _day[0], _acct, "Deposit", "", "", "", "10,000", ""),
        ("Bought 10 Apple at 228.5", _day[1], _acct, "Buy", "AAPL", "", "10", "2,285", "1"),
        ("Changed 1,150 USD to 1,000 EUR", _day[2], _acct, "Buy currency", "EUR", "USD",
         "1,000", "1,150", ""),
        ("Bought 4 SAP at 220 EUR", _day[3], _acct, "Buy", "ETR:SAP", "EUR", "4", "880", "2"),
        ("SAP dividend, tax 2", _day[4], _acct, "Dividend", "ETR:SAP", "", "", "8", "2"),
        ("Sold 5 Apple at 250", _day[5], _acct, "Sell", "AAPL", "", "5", "1,250", "1"),
        ("Changed 100 EUR to 85 GBP", _day[6], _acct, "Buy currency", "GBP", "EUR", "85", "100",
         ""),
        ("Paid an account fee of 3 USD", _day[7], _acct, "Fee", "", "", "", "3", ""),
        ("Received a return of capital of 2 USD on Apple", _day[8], _acct,
         "Return of capital", "AAPL", "", "", "2", ""),
        ("Moved 5 Apple (To account: ISA)", _day[9], _acct, "Transfer", "AAPL", "", "5", "", ""),
        *_corporate,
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
        ("Changed 300 USD to 261 EUR", _day[6], _acct, "Buy currency", "EUR", "USD", "261",
         "300", ""),
        ("Paid an account fee of 300 JPY", _day[7], _acct, "Fee", "", "", "", "300", ""),
        ("Received a return of capital of 500 JPY on Toyota", _day[8], _acct,
         "Return of capital", "TYO:7203", "", "", "500", ""),
        ("Moved 100 Toyota (To account: ISA)", _day[9], _acct, "Transfer", "TYO:7203", "", "100",
         "", ""),
        *_corporate,
    )),
    ("EUR", (
        ("Put 10,000 EUR in", _day[0], _acct, "Deposit", "", "", "", "10,000", ""),
        ("Bought 10 SAP at 220", _day[1], _acct, "Buy", "ETR:SAP", "EUR", "10", "2,200", "5"),
        ("Changed 1,000 USD at 0.87", _day[2], _acct, "Buy currency", "USD", "EUR", "1,000", "870",
         ""),
        *_apple,
        ("Sold 5 SAP at 240", _day[5], _acct, "Sell", "ETR:SAP", "", "5", "1,200", "5"),
        ("Changed 300 USD to 225 GBP", _day[6], _acct, "Buy currency", "GBP", "USD", "225",
         "300", ""),
        ("Paid an account fee of 3 EUR", _day[7], _acct, "Fee", "", "", "", "3", ""),
        ("Received a return of capital of 4 EUR on SAP", _day[8], _acct,
         "Return of capital", "ETR:SAP", "", "", "4", ""),
        ("Moved 5 SAP (To account: ISA)", _day[9], _acct, "Transfer", "ETR:SAP", "", "5", "",
         ""),
        *_corporate,
    )),
)  # fmt: skip
GUIDE_FIELD_HEADS: tuple[str, ...] = (
    "Type", "Code", "Currency", "Quantity", "Amount", "Fees and tax", "To account",
)  # fmt: skip
GUIDE_FIELD_ROWS: tuple[tuple[tuple[Kind, ...], tuple[str, ...]], ...] = (
    ((Kind.DEPOSIT, Kind.WITHDRAWAL),
     ("Empty", "If foreign", "Empty", "Amount", "Empty", "Empty")),
    ((Kind.BUY, Kind.SELL),
     ("Required", "Optional", "Shares", "Before fees and tax", "Fees and tax", "Empty")),
    ((Kind.DIVIDEND,),
     ("Required", "Empty", "Empty", "Pre-tax amount", "Tax withheld", "Empty")),
    ((Kind.INTEREST,), ("Empty", "If foreign", "Empty", "Amount", "Tax withheld", "Empty")),
    ((Kind.FX_BUY,),
     ("Its code", "¤ or empty", "Amount bought", "¤ paid", "Fee (¤)", "Empty")),
    ((Kind.FX_SELL,),
     ("Its code", "¤ or empty", "Amount sold", "¤ received", "Fee (¤)", "Empty")),
    ((Kind.SPLIT,), ("Required", "Empty", "Shares added", "Empty", "Empty", "Empty")),
    ((Kind.FEE,), ("Empty", "If foreign", "Empty", "Money out", "Empty", "Empty")),
    ((Kind.TRANSFER,), ("For shares", "If foreign", "Shares", "For money", "Empty", "Required")),
    ((Kind.RETURN_OF_CAPITAL,), ("Required", "Optional", "Empty", "Money received", "Empty",
                                 "Empty")),
    ((Kind.MERGER,), ("New stock", "Old stock", "Received", "Old shares", "Empty", "Empty")),
    ((Kind.SPIN_OFF,), ("New stock", "Old stock", "Received", "Cost share", "Empty", "Empty")),
    ((Kind.DEMERGER,), ("New stock", "Old stock", "Received", "Ratio", "Empty", "Empty")),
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
    ("Performance", "Where did the gain come from, and did I beat the market? How was each year? "
     "(Pick the same-period index on the dashboard. It is the price change only, without "
     "dividends, so a return that includes them looks that much better.)"),
)  # fmt: skip
GUIDE_STUCK_HEADS: tuple[str, ...] = ("If this happens", "Do this")
GUIDE_STUCK_ROWS: tuple[tuple[str, str], ...] = (
    ("Red text in a Check cell", "It names what is missing, for example a quantity, an amount "
     "needed, or too few shares held."),
    ("Check: Not enough in account", "A sale or a transfer took more than its account holds. It "
     "still counts as typed. A merger that gives up more than the account holds counts only "
     "what it holds. Check the account name, look for an earlier row that left Account blank "
     "or a missing buy, and for a split written for each account. For several sales or "
     "transfers on one day, unhide column B "
     "(right-click the A to C headings) and number all of that day's rows 1, 2, 3 …"),
    ("A code shows a price of 0", "First check the exchange (KRX:, KOSDAQ: for KOSDAQ). Google "
     "gives no quote for Tokyo (TYO:), Shanghai (SHA:) or Singapore (SGX:) stocks. For those, or "
     "a code Google Finance does not know, give it a manual price in ② on the Settings sheet. "
     "For a delisted code, type 0 as the manual price: the no-price note goes away and its "
     "value is worked out as 0."),
    # The mark beside a price that is not a live quote (#301, decided 2026-12-10).
    ("Holdings: Manual price, Saved price", "The row's price is not a live quote, and its value "
     "is worked out from it. Manual price is the one typed in ② on the Settings sheet, followed "
     "by its Price date when one is written. The hidden Daily assets sheet uses it only with "
     "a Price date, from that day on. Saved price is the last quote the app saved."),
    ("A name shows wrong", "Write the code in ② on the Settings sheet and the name you want in "
     "its Name cell."),
    ("An asset class is wrong", "Write the code in ② on the Settings sheet and pick its asset "
     "class. Left empty, it is guessed from the name and currency."),
    ("Cash shows below zero", "A deposit or an exchange is missing. To follow stocks only, write "
     "no deposits or exchanges at all."),
    ("Check says Over held by", "More was withdrawn, sold or changed than held. Check for a "
     "missing "
     "Buy currency or deposit."),
    ("Check: at the rate that day","A buy spent more than held: the rest is bought with the "
     "base currency at the rate that day, or today's if Google gives none. Add the Buy "
     "currency row if you exchanged."),
    ("Check: Same-day buy & sell", "The day's buy was counted first. If the sale came first, "
     "unhide column B (right-click the A to C headings) and number that day's rows 1, 2, 3 …"),
    ("Check: Duplicate ID", "The Input sheet's hidden ID column (D) is how the app finds a "
     "trade: do not delete it, and sort whole rows. Copying a row copies its ID, so the check "
     "column shows a grey 'Duplicate ID: app renews' and both rows still count. The app gives "
     "the copy a new ID the next time it opens. A row copied below the trades block shows "
     "'Duplicate ID: move into block': the app cannot give a row outside the block a new ID, "
     "so move that row into an empty row of the block."),
    ("Check: Currency unknown","Google Finance does not know this code's currency. Type it "
     "in the Currency cell of one row of the code (USD, say). Until then it is left out of "
     "totals."),
    ("Check: Code, … the base", "On a Buy or Sell currency row, Code takes the currency bought "
     "or sold, in three letters. The base currency is not foreign: do not type it there. "
     "Until then the row is left out of totals."),
    ("Check: Code = Currency", "A Buy or Sell currency row has the same currency in Code and "
     "Currency. Type the currency received in Code and the one given in Currency. Until then "
     "the row is left out of totals."),
    ("A rate shows 0", "Google has no rate for it, no rate was saved, and no Buy or Sell "
     "currency row of it has an amount. If you use the sheet alone, add the exchange you made: "
     "its rate is used. The app keeps the last rate it saw and uses it. It saves rates while "
     "the Save rates cell on the Settings sheet is true; set it to false and the app stops "
     "saving new ones. Rates already saved are still used."),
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
    ("Foreign in ¤", "Foreign money coming in (a deposit, a sale, a dividend) is valued at the "
     "rate that day; money going out at the average cost of what is held, or the rate that day "
     "with none held. With no rate for the day: the average cost, else today's rate."),
    ("FX gain", "Taken only when foreign cash is sold for ¤; a stock bought with it carries its "
     "cost. The foreign cash left is valued today."),
    ("Cash", "With any deposit or exchange, cash is counted too; with none, only stocks are."),
    ("Colors", "Up is green, down is red. Blue text cells are only on the Input and Settings "
     "sheets."),
    ("Limits", "Trade rows have no limit (Input is formatted to 1,000; add rows below). Up to 200 "
     "codes priced. Assets over time: the last 5 years, past prices for up to 100 codes."),
    ("Hidden sheets", "Trade calc, Holding calc, Currency calc and Rates and lists calculate. Open "
     "them from View > Hidden sheets."),
    ("Time zone", "Right after an import the time zone may not be where you live: set File > "
     "Settings > Time zone to where you live (in Korea, Seoul)."),
)  # fmt: skip
