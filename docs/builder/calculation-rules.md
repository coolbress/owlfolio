# Calculation rules

How the template turns the trades written on the input sheet into holdings,
costs, cash and gains. The sheet's formulas follow these rules, and so does
`owlfolio.reference`, an independent Python model of them. The check sheet of
an example build (`--sample`, `--edge-sample`) sets the two side by side; both implementing the same
rules apart is the evidence that the formulas are right.

Carried over from the earlier private prototype's README, unchanged in
substance.

The base currency. Where these rules say "won", read the template's base
currency (#38): the one written on the contract sheet when the template is
built (`owl_base_currency`). Every other currency is foreign. The base's own
rate is 1, a foreign currency's rate is fetched as `CURRENCY:<x><base>`, and
realised and open FX gains are in the base. A code's currency is guessed
from its exchange whatever the base (below).

## Trades

- The input sheet is the only source. Every other sheet is calculated from it.
- A row counts only when it has both a type and a date. A type the sheet does
  not know hands on nothing, its code included (#107): no name or price is
  looked up for it, and its check column says so. Types that carry only
  an amount (deposit, withdrawal, dividend, interest) ignore the quantity
  column; their amount goes in the amount column.
- A buy's or a sale's amount is its executed total before fees and tax, not
  the price per share (#47); its price per unit is that amount over its
  quantity.
- An exchange (Buy currency, Sell currency) holds the currency bought or
  sold in the code column, the money's currency in the currency column (the
  base, or empty for it), the foreign amount in quantity and the money paid
  or received in amount (#47); its rate is the amount over the quantity. Its
  code is no holding.
- An exchange between two foreign currencies is one row too (#49): a Buy
  currency receives its code and gives its currency, a Sell currency gives its
  code and receives its currency, so `Buy currency · EUR · USD · 920 · 1,000`
  and `Sell currency · USD · EUR · 1,000 · 920` are the same conversion. The
  fee is in the row's currency: a Buy currency gives the amount and the fee, a
  Sell currency receives the amount less the fee. A row whose code is its
  currency is no exchange and is left out, as is a Sell currency whose amount
  less its fee is not above zero (it would receive nothing). The sheet and the
  reference model both follow this. The input sheet's check column marks the
  rows left out (#49, decided 2026-12-06): a code that is its currency
  `종목과 통화가 같음: 하나 고치기` / `Code = Currency: fix one`, money that is
  no currency `통화 모름: 통화 칸에 적기`, a Sell currency receiving nothing
  `금액 필요`; and giving more than is held `보유보다 80 USD 더 바꿈` /
  `Over held by 80 USD`, as #47's overdraw does. The grey same-day note
  covers the currency given by the same rule as a Sell currency.
- Trades may be written in any order. Every running value (quantity held,
  moving-average cost, foreign cash and its won cost, the "sold out" epochs)
  is calculated in date order. A trade added at the bottom with an earlier
  date counts on its date. Inserting or deleting rows on the input sheet is
  fine: the calculation sheet reads the same row numbers.
- One day's trades count in two orders, not in their row order (#47 piece
  11a, decided 2026-12-05; #71's rule 2, #72's two keys):
  - cash (each currency's balance, average rate and shortfall conversion):
    deposit, dividend, interest, split, sell, buy currency, sell currency,
    buy, withdrawal, so that a sale pays for a buy of the same day; a
    currency bought comes before one sold, as in the holdings (decided the
    same day). An exchange with the base moves one foreign currency and the
    base, which keeps no average, so exchanges of different currencies give
    the same result in any order. An exchange between two foreign currencies
    comes after Buy currency and before Sell currency, whichever word it is
    written with (decided 2026-12-06 on #49): money comes into a currency from
    the base first, is converted, and goes back to the base last. Such
    exchanges go by their row, or their Order number. On the sheet the cash
    key gives them the place after Buy currency and moves every later type
    one place on (ten places, 0 to 9);
  - holdings (each code's quantity, cost and realised gain): split, buy,
    sell, so that a code bought and sold on one day never goes below zero.
    A buy or a sale is worth in the holdings what the cash order made it.
  - A row with a number in the hidden Order column (B) comes before the
    other rows of its day, by its number. Rows with the same number, or with
    none, go by the order above, then by their row.
  - Without numbers, a code or a currency sold and bought back on one day
    counts the buy first, so the gain uses the average with that day's buy
    in it. A number on the day's rows gives the real order.
  - The check column notes such a day in grey, `같은 날 사고팖: 산 것 먼저
    계산` / `Same-day buy & sell: buy first`: on a Sell row whose code was
    also bought that day, and on a Sell currency row whose currency was also
    bought that day, while none of that day's rows of the code or currency
    has an Order number and some was held before the day (held none, the buy
    certainly came first). The guide's "When stuck" table says how to number
    the rows. Any red message comes first; of the grey notes, this one comes
    before "at the rate today", which a same-day sale of all the currency held
    can show only because the day's buy was not counted first.
  - The Order column (B) takes a whole number from 1 to 99 or nothing. In
    Google Sheets, a number outside 1 to 99 or text is refused as it is
    typed; a decimal (2.5) and a pasted value go in, since Google Sheets
    imports the whole-number rule as "a number between 1 and 99". The check
    column names any such value in red, `순서는 1~99 정수` / `Order: a whole
    number 1 to 99`, and it counts as no number (checked in Google Sheets on
    #131, 2026-12-05).
  - The reference model (`reference.py`) and the sheet (piece 11a-2) both
    follow it; the sheet's two keys are described under "Running values"
    below. The samples have no day where it differs from the row order.
- A sale of more than is held only raises a warning in the row's check
  column; the calculation still includes it. So does a sale of more than its own account
  holds while enough is held in all, with its own words (#75, decided 2026-12-07); the
  warning for all that is held comes first.
- A code left with a quantity below zero (sold, never bought: usually a buy
  row left out) keeps that quantity and its cost in the calculation. The
  holdings view's table and count of holdings list only quantities above
  zero, so the code is not in them. Its value (quantity times price, below
  zero) is still in the sums of every holding's value, which is what the
  total stock value and total assets add up: with a price it lowers them,
  without one it adds nothing. The dashboard's alert line and a line under
  the holdings view's totals row name the code (the first three and a count) and
  say to look for a missing buy row on the input sheet. Short selling is not
  a supported position.

## Codes, names and currencies

- Codes are not registered anywhere. Each code appears in the input sheet's
  list of codes found in the trades in the order of its earliest trade by
  the holdings key (date, Order number, type, row), not its topmost row
  (decided 2026-12-04; #47 piece 11a). The rebalance table's codes, the
  holdings view's sold-out list and the ranks' tie-break follow the same
  list. A code is trimmed and upper-cased, nothing more. A US ticker is
  written alone (`AAPL`) and another market's with its exchange
  (`KRX:005930`, `KOSDAQ:` for KOSDAQ); `005930` and `KRX:005930` are two
  holdings, and a bare six-digit code on a trade row that has a type and a
  date is flagged in its check column with the form to write.
- The rebalance table lists only the codes held now or given a target
  weight, in that order; a code sold out with no target takes no row. Its
  50 rows show the first 50 such codes, and the footer says how many more
  there are only when there are any. The totals above and beside it (the
  target total and what is left, the buy and sell amounts, the share of new
  money, the target by asset class, the furthest code) and the dashboard's
  rebalancing line read every code, in the table or not (decided
  2026-12-10; #299).
- The name and currency come from Google Finance. The asset class comes from
  the name and currency: a name containing a fund word (ETF, TRUST, KODEX
  and the like) is an ETF; otherwise a holding in the base currency is a
  domestic stock (`Domestic stocks` in English, in every base) and any other a
  foreign stock.
- A name or asset class set in the ticker settings table overrides these. A
  currency written on a trade row overrides Google's; written on several rows
  of a code, the bottom row wins. The check column of each other row whose
  written currency differs (trimmed, any case) says so in red and names the
  one the code is counted in, `통화 다름: 다른 줄의 GBP 로 계산` /
  `Counted in GBP (other row)` (#293); a row with none is not marked.
- A code Google Finance does not know shows its code as its name. Its
  currency is guessed only where near certain (`money.GUESSES`, #38): `KRX:`
  and `KOSDAQ:` the won, `TYO:` the yen, `NYSE:`, `NASDAQ:`, `NYSEARCA:`,
  `NYSEAMERICAN:` and a plain US ticker (one to five letters, no prefix, a
  share class such as `.B` allowed) the dollar.
  The ticker table says "currency guessed".
- A code with none of the three that a corporate action brought in takes the
  old stock's currency (#75), and the ticker table says "currency guessed"
  for it too. The old stock is the one its lowest corporate-action row names,
  and only that stock's written, Google or guessed currency counts: one step,
  so a stock that took its currency gives none to a later one, and an old
  stock with no row of its own in the code column gives none. A merger into a
  stock of another currency needs that currency written on a row of the new
  stock.
- Any other code, a bare six-digit
  code included, has no currency until one is written on one of its rows;
  until then every row of it, cash movements, dividends and realised gains
  included, is left out of every total, its rows ask for a currency, and the
  dashboard and the holdings view name it. An exchange row is left out the
  same way while its code is not three letters, is the base, is the same as
  its money, or its quantity is not a number above zero (text included, #428), and
  while its money is neither blank, the base nor three letters.
- A buy or a sale whose quantity is not a number above 0 (blank, 0, below 0,
  text or TRUE/FALSE) is left out whole until the cell is fixed: no total takes its
  shares, its money or its fee (#224, decided 2026-12-08). The check column asks
  `수량 필요` / `Quantity needed` (an earlier message of that column shows
  first), and the dashboard's warning line begins by counting such rows that
  have a date, those of unknown currency included.
- Such a row is still a row of the sheet (decided 2026-12-08), as a row of
  unknown currency is: a currency written on it holds for its code, a code with
  no other row shows among those sold out, its account is listed, and its Order
  number can hide the same-day note of another row. Its date is not the first
  trade day (`owl_first_day`), which is the earliest date among the rows the
  totals count, so the performance sheet's "since" day and the index
  comparisons start at the first counted trade (#234, decided 2026-12-10).
- Target weight, manual price, name and asset class live in the ticker
  settings table, one row per code, and are looked up by code (normalised as
  above), never by row position: reordering or adding trades leaves each
  setting on its code. A settings row whose code is in no trade does nothing
  and is flagged in the table's check column; a code typed twice is flagged,
  and the upper row is the one read. A row with a setting but no code is read
  by nothing and is flagged too.

## Cost and realised gain

- Average cost is a moving average, per code, across all accounts.
- A buy's fee is added to the cost. A sale's fees and taxes are taken from the
  realised gain.
- A sale removes the sold share of the cost (sold quantity over quantity held
  before the sale), in the code's currency and in won. The realised gain is
  the sale's won value less the won cost removed.
- A split adds quantity and leaves the cost unchanged.
- A fee (#75) takes money out of its currency and counts as a cost, not as money out: net
  deposits stay, the total gain falls. In a foreign currency it leaves the pool at its
  average, as a withdrawal does, and books no FX gain.
- A foreign pool spent down to less than 0.001 (DUST) is empty, and an empty pool holds no
  cost: what is left of its cost is booked as an exchange gain or loss, not carried into the
  next purchase (decided 2026-12-14, #426). Spending 99.9995 of 100 USD bought at 1,400
  books a loss of 0.70 KRW, and the next 100 USD bought for 140,000 has a cost of 140,000.
- A return of capital (#75) is money in that lowers the code's cost, not income: the cost
  falls by the amount, in the code's currency and, in proportion, in the base. Its base
  value less the base cost removed is a realised gain, as a sale's is (#50, decided
  2026-12-13): the part beyond the cost left, and what the exchange rate moved since the
  purchase. A code not held is all gain. Worked: shares bought for 1,000 USD at 1,200 KRW,
  then 100 USD returned on a day at 1,400: cash gains 140,000 KRW, the cost falls by
  120,000 and 20,000 is realised, so the gain's parts add up to the total gain.
- A position is one per code across accounts. An account keeps only its cash by currency
  and its quantity by code; its cost is that quantity at the code's average cost
  (decided 2026-12-07). A transfer (#75) moves cash or quantity between two accounts and
  changes no total, position or pool; one with no sending account or no other account
  moves nothing, and so does a quantity (shares) or an amount (money) that is not above
  zero (decided 2026-12-07). In each
  account's net deposits, what moves is taken from the sender and added to the receiver:
  money at its value in the base, shares at their quantity at the code's average cost
  (decided 2026-12-07). Account names lose their outer and doubled spaces, and names that
  differ only in case are one account, spelled as its first row has it. A share transfer
  of more than the sending account holds still moves; the sheet marks it, to warn of it
  (decided 2026-12-07).
- In one day, a return of capital takes interest's place in the cash order, and a fee and
  a money transfer a withdrawal's (`reference.SHARES_PLACE`: the sheet's cash key has no
  place left); rows of one place go by their row, or their Order number. In the holdings a
  return of capital and a share transfer come after the day's buys and before its sales.
- A corporate action (#75) reads like an exchange: Code is the new stock received,
  Quantity the shares received, Currency the old stock given up. It moves no money and
  books no gain, and it acts on the old stock in the row's own account only (decided
  2026-12-07): what is received arrives in that account. A row whose old stock is blank,
  the same as the new one, or not held in that account, or with no shares received or
  nothing above zero in Amount, changes nothing. One day's corporate actions run in the
  order of their rows. The cost moves as
  it is, the two stocks being taken to be in one currency; for the same reason a new
  stock whose currency nothing else gives takes the old stock's. After the day's
  transfers, before its sales.
  - Merger or ticker change: Amount is the old shares given up (at most what the account
    holds); that share of the position's quantity and cost moves to the new stock.
  - Spin-off: Amount is the share of cost that moves, typed as printed (`20.26%` is stored
    as 0.2026; a number above 1 is divided by 100, so exactly 1 is a whole, 100%); the old
    shares stay, and the account's share of the cost moves.
  - Demerger: Amount is the ratio; the account's old quantity and its cost both shrink by
    it, and that cost moves to the new stock. A ratio below 0 or above a whole changes nothing.
  - An action gives up, and moves the cost of, at most all that is held of the old stock
    (decided 2026-12-07): an account's share can pass it after another account sold or sent
    more than it had.
  - An action that would leave less than 0.001 (DUST) of the old stock gives up all of it,
    and all its cost (`IF(h-w<0.001,h,w)`); less than 0.001 held, in the account or in all,
    is none held. Decided 2026-12-14 (#426).
  - An account's shares are not rounded to zero below 0.001: the sheet adds them up and
    rounds to 8 places, so 0.0005 of a share stays in its account with its share of the
    cost. Only cash below 0.001 is zero.
  - In the sheet an action reads what its account holds of the old stock, which an earlier
    action may have given or taken, so the actions are worked out one by one in the
    holdings order, from the trades' and transfers' own quantities (`거래 계산` CJ).
  - The part of the cost that stays on the old stock follows from the quantities alone
    (`거래 계산` CL). The cost that arrives is then worked out one action at a time, beside
    what the trades alone add, first in the stock's currency and then in the base.
  - The input sheet's check column (decided 2026-12-07) names in red what such a row lacks:
    a code, the old stock, one different from the new, a quantity, the shares given or the
    ratio, a ratio above a whole, an old stock the account does not hold, and a merger
    giving more than it holds (calculated as what it holds). In grey, a demerger notes the
    part of an old share left over, unrounded, for a Sell if it was paid in cash. A bare
    number as the old stock gets the hint a bare code gets. A row whose date no day can be
    read from is no action.
- The Currency cell has no list (decided 2026-12-08): Google Sheets marks every value off a
  list rule, a corporate action's old stock included. The check column says in red,
  `환율 없는 통화: 통화 칸 확인`, a value `통화 계산` has no rate for, which counts as 0 in the
  totals: a typo, a stock code, or a currency neither Google, the app nor an exchange row gave
  a rate for. A corporate action's Currency, its old stock, is not looked up. A value a lower
  row of the same code overrides is in no sum, so it is not listed there and is named too,
  even when it is a real currency.
- The input sheet's Amount shows two decimals, and up to eight when more are typed, so a
  spin-off's or demerger's ratio reads as typed (decided 2026-12-08). One format for the whole
  column: a conditional format in Google Sheets cannot set a number format.
- The sheet shows a fee only as less cash: no view totals the fees. With cash tracking off,
  a fee stands in for money put in, as a buy does, so that the gain still falls by it.

## Exchange rates for foreign trades

- No row holds a rate (#47). A foreign trade's won value uses its day's rate (#50), the
  average rate of the foreign currency held at the time (the currency's won cost over
  its balance) or, as the last resort, today's rate, in the order the next lines give; an
  exchange's is its own, the won over the foreign amount.
- A day's rate is the last one on or before that day in the past rates below, so a weekend
  takes Friday's (`거래 계산` CU). When Google gives none, a row is valued by the rest of
  the order, as before #50 (decided 2026-12-13): the average held, or today's rate with
  none held, which the row notes in grey. The reference model refuses a row that comes to
  today's rate, as its value depends on the day the sheet is opened.
  - Money coming in (a deposit, a sale's proceeds, a dividend, interest, a return
    of capital) takes its day's rate, then the average held, then today's rate.
    A return of capital is among them by the decision of 2026-12-13. One of these
    rows that takes money out (interest typed below zero, a fee above the amount)
    follows the next line instead.
  - Money going out (a withdrawal, a buy, a fee, the currency an exchange between
    two foreign currencies gives) takes the average held, and its day's rate only
    when none is held, then today's.
  - A buy's shortfall is converted at the buy's day's rate, and at today's only
    when that day has none (decided 2026-12-13): its cost does not move daily.
  - An exchange with the base keeps its own rate.
  Worked: 1,000 USD bought for 1,200,000 KRW, then a dividend of 100 USD on a day
  at 1,400 is worth 140,000 KRW, not 120,000, and the 1,100 USD held cost
  1,340,000 KRW.
- The check sheet leaves out what past rates decide (decided 2026-12-13): the model is run
  at two sets of them far apart, and an item the two give differently is not compared.
- Rates are kept into the base and only shown otherwise (#47, `money.rate_way`):
  the won and the yen per 100 JPY, any other pair the way that is 1 or more,
  decided by today's rate so an average reads the same way, with both codes
  where there is room ("1 USD = 1,400.00 KRW"). A percentage beside a rate is
  the change of the foreign currency's value in the base, whichever way it reads.
- Today's rate (#47): Google's pair, then Google's pair through the dollar (the
  currency in dollars times the dollar in the base), then the rate the app
  saved, then the latest-dated exchange's own rate (its amount over its
  quantity, among exchanges with an amount; on one date the one counted
  last in the cash order: an unnumbered row after a numbered one, a Sell
  currency after a Buy currency, then the lower row), else 0, which the
  dashboard warns of.
  When the exchange's rate is used, the dashboard names the currency and the
  exchange's date, and the currency view shows the date where Google's
  three-month chart would be. That rate is read from the typed amount and
  quantity, not the trade calculation's rate column, which reads today's
  rate.
  The saved rate carries the day the app saved it (#130, `owl_saved_rate_dates`). When
  it is the rate used (neither Google's pair nor the one through the dollar gives a
  rate, and the saved code is the currency's), the dashboard names the currency and
  that day; a day that is not a date above 0 (text, empty) is named as unknown. When
  Google gives a rate again the saved one is not used and the line goes. With nothing
  saved the order is as before: the exchange's rate, else 0 with the red warning.
- Past rates (#50) are one table, the hidden sheet `지난 환율` / `Past rates`: for each
  foreign currency in the trades, Google's daily rates of its pair with the base; when
  that pair has no rate at all, its rates in dollars, each times the dollar's last rate
  in the base on or before that day. It starts 10 days before the first trade, so that
  a first trade on a holiday finds a rate, and ends today. It holds 8,000 days, almost
  22 years: with an older first trade it starts later, and an earlier day has no rate.
  A day without a rate has no row; its rate is the last row's before it.

## Past closes

The hidden sheet `지난 시세` / `Past closes` holds Google's daily closes for the history of
total assets (#50), which `날짜별 자산` / `Daily assets` computes from them.

- The history goes back to the first trade, five years at most.
- Its codes are those of known currency held at the end of one of its days: the ones held
  now first, then the ones sold since, each in the holdings sheet's order. The first
  hundred get their closes. A sold one counts as held when its shares last changed after the
  history's first day and after the day they first did; a dividend or a row left out of the
  totals changes none. So a code bought and sold on one day only takes no slot, but one sold
  before the history and traded within a day in it takes one it does not need.
- A code's closes start 10 days before its shares first changed, or before the history when
  that is later, so that a first day on a holiday finds one.
- A close in a minor unit (pence) is divided into its currency, as today's price is.
- A day without a close has no row; its close is the last row's before it, however old. A
  code whose last close is older than those 10 days has none at the start.

## Foreign cash

- Each foreign currency is one balance that carries a won cost.
- Money coming in (an exchange from won, a sale, a dividend) adds its amount
  and its won value.
- Money going out (a buy, a withdrawal, an exchange back to won) removes the
  balance's share of the won cost, and that cost moves with it: a stock bought
  costs it. Only an exchange back to won books a realised FX gain, the won
  received less the cost that left (#47).
- An exchange between two foreign currencies (#49) is money going out of one
  and coming into the other: the currency given leaves at its average, as a
  withdrawal does, any part beyond what is held at its value, and that cost
  is the cost of the currency received. It books no FX gain; the gain waits
  for the money to come back to won. Base KRW: 1,300,000 KRW → 1,000 USD →
  920 EUR, later sold for 1,600,000 KRW: the euros cost 1,300,000, and the
  last row books +300,000. A cost may come back into the currency it left
  (EUR → JPY → EUR). With none of the currency given held, its cost is its
  value at the day's rate, as a withdrawal's is.
- Money going out beyond what is held (a withdrawal or an exchange back to
  won larger than the balance) is flagged in red on its row, and the part
  beyond leaves at a cost equal to its value: an exchange's at its own rate,
  any other at the average held. It books no FX gain, and the balance and its
  won cost both go below zero, so a later deposit or exchange from won adds
  to what is owed (#47).
- A buy larger than the cash held converts the rest from won at its day's rate
  first (the integrated-margin case, #47 and #50), noted in grey on its row: the
  currency is at zero after it, and the stock costs the won cost held plus
  the shortfall at that rate, and books no FX gain. With no past rate for the
  day it is today's, the note says so, and the cost moves daily. A
  currency already below zero is brought back to zero by the same buy. The
  formulas cannot read the balance a buy leaves (it would read itself): the
  won converted up to a buy is the most that any buy of the currency left its
  running sum without conversions below zero, and a buy's shortfall is what
  it adds to that.
- What remains is valued at today's rate.
- So the money made is: unrealised gain + realised gain + dividends and
  interest + FX gain.

## Accounts, asset classes and cash tracking

- Nobody writes a list of accounts or asset classes. The accounts written on
  trades and the asset classes of the holdings are collected on their own.
- Cash is tracked when the trades contain at least one deposit or exchange
  from won. Without one, the template values only the holdings.

## Total assets on past days

The history of total assets is computed from the trades, never recorded (#50). The hidden
sheet `날짜별 자산` / `Daily assets` and the reference model (`owlfolio.reference_daily`) follow
these rules; `성과` / `Performance` shows the history, newest day first, and its cards and
charts and the dashboard's read the hidden sheet. The sheet has one row for each day on the
calendar from the history's first day to today, whether or not the rates and the closes have
that day.

- A day's total is the cash and the holdings after that day's trades, each in the base at
  the day's rate (the last one on or before it, else today's). With cash tracking off, only
  the holdings count, and buys and sales stand in for money in and out, as in net deposits.
  Cash tracking is one setting for every day: a deposit written on any date turns it on, and
  an exchange between two foreign currencies does not. Cash within a tenth of a cent of zero
  is zero and needs no rate.
- A holding is counted in today's shares, because Google's past closes are adjusted for
  splits (decided 2026-12-13): the day's quantity times, for each split row after that day,
  the shares held after the split over those before it. Worked: 10 shares, a split row of
  +90 later, and a past close of 115 give 11,500, not 1,150. A split comes before its day's
  trades, whatever their Order numbers: the shares before it are those the day before left,
  and the shares after it add the day's split rows. Only split rows do this, not corporate
  actions. The ratio is the code's, across accounts: when two accounts write one split on
  different days and the code is traded between them, the days before are miscounted.
- A day without a close takes the last one before it, however old (decided 2026-12-13).
- A code with a typed price counts at it from the day the price was typed; before that day
  at the close, else at its cost in the base. With no day typed, the history never uses the
  price, today included (decided 2026-12-13); the cards do. A code with no close by a day
  counts at cost on that day.
- 100 codes get their past closes: of those held on any day of the history, the ones held
  now first, then in order of their first trade. A code past them counts at cost (decided
  2026-12-13), or at its typed price from that price's day; the warning names those that
  counted at cost on a day.
- The part valued by hand is what counts at a typed price or at cost.
- On the sheet, a split with no number in its quantity changes nothing, and a row whose date is
  text (pasted, not read as a date) is in no past day, neither its shares nor its money.
- Today's row follows these rules too (decided 2026-12-13): valued in another way on the last
  row alone, the total would jump there and make the last return and the drawdown wrong. Only
  the prices are of now: a code with a past close counts at Google's live quote, and a
  currency at its live rate; when one cannot be read, at the last close or past rate. A
  saved quote is never used, and a saved rate only where no past one is, on every day alike,
  as they can be older than the last close or past rate. Google's quote is not
  asked for a code with a manual price, so with no price day, or one still to come, it counts
  at its last close.
- So today's row may differ from the total on the cards: by a code at cost, which the part
  valued by hand shows, by a manual price with no day, by a saved quote or rate, and by a row
  dated after today or with text for its date, which the cards count.

### Daily returns

Decided 2026-12-13, one formula for every day:

    1 + return = (total at the end of the day + money taken out) / (total of the day before + money put in)

- Money put in on a day is there from its start, and money taken out until its end; the two are
  not netted first. Worked: 10,000 held, 5,000,000 put in and a purchase that closes 1% lower is
  -1%; a first day bought at 1,000,000 and closed at 1,020,000 is +2%; 1,000 held, 1,000 put in,
  1,000 taken out and 1,100 left is 2,100 / 2,000, +5%.
- Foreign money put in or taken out counts at its day's rate, as the totals do, not at the
  average cost that net deposits have. Worked: 2,000 USD put in at 1,300 and 1,000 of it taken
  out on a day at 1,400, the same as the day before, is (1,400,000 + 1,400,000) / 2,800,000, 0%;
  at its cost of 1,300,000 it would read as -3.57%.
- A day whose divisor is 0 or less (below 0.001, a rounding remainder) has a return of 0, and
  the index goes on from where it was.
- So does a day whose total assets are below 0 at its start (the total of the day before) or at
  its end (below -0.001): a total below 0 means a missing row, not a loss. Worked: 1,100 held
  falls to -500, which would be -145% and leave the index below 0 for good; with 600 put in on a
  later day that starts at -300 and ends at 700, 700 / 300 would be +133%. Both days are 0%.
- With cash tracked, only deposits and withdrawals are money put in and taken out: dividends,
  interest and fees are earned or lost, and a transfer between accounts moves nothing. With cash
  tracking off, buys and fees stand in for money put in, and sales, dividends, interest and
  returned capital for money taken out; a dividend is then still earned, as its money leaves
  what is counted.
- The index starts from 1 before the first day and multiplies each day's 1 + return: the
  time-weighted return. Its peak starts from that 1 too, and the drawdown is the index over its
  highest so far, less 1, so taking money out is not a fall.
- When the first trade is older than the history, the first row has a return of 0: the total of
  the day before it is not computed.
- The time-weighted return card is the index today less 1, "from peak" is today's drawdown and
  the largest drawdown is the lowest of the history, so all three cover the last five years.
  The index of the same period beside them starts at the first trade, however old.
- A fall of less than 0.05% shows as 0.0%, so "from peak", the largest drawdown under it and
  the dashboard's line count it as the peak (decided 2026-12-13).
- `성과` / `Performance` shows the share valued by hand: the part at a typed price or at cost
  over the total, empty on a day whose total is 0 or less.

### Statistics of the weekly series

Seven figures, for the portfolio and for the benchmark, from the weekly series (each week's
Sunday and today): a level of 1 at the history's first day, then 1 plus the return since then,
one level per row. A weekly return is a level over the one before it, the first and last weeks
included though they are shorter.

- Under 35 days of history every figure is empty; under 365, CAGR and Sharpe are.
- CAGR: the last level to the power of 365 over the days since the first day, less 1.
- Drawdown: a level over the highest so far (the starting 1 included), less 1; the deepest and
  the last one. It reads weeks, so it can differ from the daily drawdown of the cards.
- Volatility: the sample standard deviation of the weekly returns, times the square root of 52.
- Sharpe: CAGR less the settings sheet's risk-free rate, over volatility; empty without a rate
  or with a volatility of 0.
- A month's level is its last row's; its return is that over the month before (the first over
  1). The worst month and the share of months above 0 count the current, unfinished month.
- A difference is the portfolio's figure less the benchmark's, empty when either is.
  `owl_return_difference` is `owl_twr` less `owl_benchmark_change_5y`.
- The benchmark's figures exclude dividends.

The reference model is `owlfolio.reference_stats`. `tests/test_reference_stats.py` works out the
sheet's own formula text with a small calculator (`tests/sheet_eval.py`) and compares it with
the model on the same series; it is not Google Sheets, where the values are looked at.

### Realised gain by year and month

`owl_realized_by_month` is three years, this one first, by twelve months: the trades' realised
gain in the base, the column and the month key `owl_months` uses, so a trade counts in the
month of its own day, valued as its row is (Exchange rates for foreign trades, above). Sales and returns of capital beyond cost count;
dividends, interest and exchange gains do not. A month with no sale is 0; a month before the
first trade's, a month to come and every month without a trade are empty.

## How the calculation sheets compute

- One formula per column, an array formula in its first data row, which grows
  with the rows written. There is no limit on the number of trades.
- On the input sheet, which people sort, the automatic columns beside the
  trades and beside the ticker settings table fill from their heading cell
  instead: the heading's text, then the array below it. Sorting the data rows,
  even with those columns selected, leaves every formula where it is.
- Codes, currencies, accounts and asset classes are not fixed in advance;
  only those in the trades appear.
- Cells that call Google Finance cannot be array formulas, so 200 ticker
  slots and 12 currency slots are laid out in advance. (The prototype's README
  said 100 tickers and 1,000 trades; its builder already used these numbers.)
- A running moving average depends on the rows before it. To compute it as
  an array: each sale multiplies the cost by (1 - sold quantity / quantity
  before the sale), so the cost at any row is the sum of each earlier buy's
  cost times the product of every reduction since. A product is the
  exponential of a sum of logarithms, so per-code running sums (SUMIFS)
  compute it. Selling everything makes the factor 0, whose logarithm does not
  exist: each time, an "epoch" counter goes up, and only buys of the same
  epoch are summed. The foreign cash won cost uses the same method. Money
  spent past zero makes its factor (balance after over before) negative: the
  logarithm takes its size, and a running count of such rows gives the sign
  (#47). A sale past zero starts an epoch instead, at the cost of its excess.
  No cost column reads the average held, since that would make them read
  themselves. A foreign balance within a tenth of a cent of zero is zero, so
  cents spent to the last cent leave nothing beyond the pool; it is not
  rounded with ROUND, which in Google Sheets adds 1e-8 to 1,300,000 at eight
  decimals. A row's realised FX gain within the same distance of zero is
  zero too: money spent at its cost left 2.3e-10 (#129's case 4).
- An exchange between two foreign currencies (#49) is one row with two
  currencies. Its row's currency is the one given, which leaves as a
  withdrawal does; the currency received and its amount are columns of their
  own, added into that currency's running balance and cost. The cost carried
  is the money given at the average of the currency given, and that average
  may hold costs carried in by earlier such rows, so read row by row the cost
  columns would read themselves. Instead every such row's cost is solved at
  once: the cost columns are first summed from everything but those rows
  (FX_KNOWN), and the costs carried are x = (I - M)^-1 v, a system as large as
  the number of such rows, built from them alone by FILTER and solved with
  MINVERSE and MMULT; then the cost columns add them. With none, there is no
  matrix, and the received currency's extra running sums are not reached
  (decided 2026-12-06). A trial in Google Sheets (2026-12-06) recalculated a
  sheet of 300 such rows in about 2 seconds and of 1,000 in about 13.
- "Earlier" in those running sums is decided by one of two order keys per
  row (#47 piece 11a): each currency's running values follow the cash key,
  each code's the holdings key. A key is the date's serial number (any time
  of day dropped) times 10^9, plus the row's place in its day times 100,000,
  plus the row number. The place is the Order number (a whole number from 1
  to 99; anything else counts as empty, 100) times 10 plus the type's place
  in that key's order (0 to 9), read from the typed type word: the type
  column reads the holdings sheet's codes, which are sorted by the holdings
  key, so reading it would be a circular reference. So the date comes
  first, then numbered rows
  by number, then the type, and the row breaks the last ties; up to 99,999
  rows fit, and the key stays at fourteen digits, below the fifteen a
  number keeps exactly and writes out in full as text. No formula compares
  row numbers alone. The (date, row) key cost no measurable time over the
  row key at 2,000 trades (#4); the type's place and the Order number add
  no lookup.
  `owlfolio build --lang ko --base KRW --sample --shuffle SEED` writes the sample trades in a
  shuffled order, to see the check sheet still match.

## Where the reference model is narrower than the sheet

`owlfolio.reference` began as a port of the prototype's `check.py`. It now
runs the trades in the sheet's two orders (#33, #47 piece 11a), keys codes as the sheet does
(trimmed and upper-cased, nothing more), lets a currency written on any row of
a code hold for all its rows (the bottom row on the sheet wins), counts a sale of a code
never bought, and needs no rate for a split (#32). What remains different:

- Google Finance is not consulted: a code with no currency written takes the
  guess (`money.GUESSES`) or, with none, is left out, as for a code Google
  Finance does not know. Where Google knows a currency the guess lacks, the
  sheet counts the code and the model does not.
- A dividend of a code never bought or sold adds no position; the sheet lists
  the code with nothing held.

None of these occurs in the trades of either sample (`--sample`,
`--edge-sample`).

## What breaks on import into Google Sheets

Found while building the prototype:

- An open-ended range like `A5:A` fails as a formula error on import. The
  builder writes `A5:INDEX(A:A,ROWS(A:A))` instead (`owlfolio.sheet.refs.down`).
- A range on another sheet must name that sheet on both halves:
  `'Input'!$D$5:INDEX('Input'!$D:$D,…)`. With the name only on the first
  half, Google Sheets puts the INDEX half on the formula's own sheet and
  refuses the range ("Range can only reference one sheet"). Found in #4.
- `SUMIFS` and `COUNTIFS` do not spread their criteria row by row inside an
  array formula. One criterion uses `SUMIF`; several use
  `MAP(…, LAMBDA(…))`, one row at a time.
- The time zone cannot be stored in the file. A file uploaded and converted
  through the Drive API, as the app does, starts on America/Los_Angeles
  (measured in #4); a file uploaded to Drive by hand was not measured. After
  importing, set it under File > Settings to where the person lives (Seoul in
  Korea); the guide says the same in every build (#132).
- Opened in Excel or Numbers, Google Finance prices and in-cell charts
  (`SPARKLINE`) show as errors: the template is for Google Sheets only.
