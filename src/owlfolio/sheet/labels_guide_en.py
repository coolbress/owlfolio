"""The guide sheet's English words, one table per Korean table in `labels_guide`.

`labels_en` imports them, so the build's key check and every reader find them there.
"""

from __future__ import annotations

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
