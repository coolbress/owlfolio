# Calculation rules

How the template turns the trades written on the input sheet into holdings,
costs, cash and gains. The sheet's formulas follow these rules, and so does
`owlfolio.reference`, an independent Python model of them. The check sheet of
the `--sample` build sets the two side by side; both implementing the same
rules apart is the evidence that the formulas are right.

Carried over from the earlier private prototype's README, unchanged in
substance.

## Trades

- The input sheet is the only source. Every other sheet is calculated from it.
- A row counts only when it has both a type and a date. Types that carry only
  an amount (deposit, withdrawal, dividend, interest) ignore the quantity
  column; their amount goes in the price column.
- Trades may be written in any order. Every running value (quantity held,
  moving-average cost, foreign cash and its won cost, the "sold out" epochs)
  is calculated in date order; trades of the same date count in their row
  order, the row higher on the sheet first. A trade added at the bottom with
  an earlier date counts on its date. Inserting or deleting rows on the input
  sheet is fine: the calculation sheet reads the same row numbers.
- A sale of more than is held only raises a warning in the row's check
  column; the calculation still includes it.

## Codes, names and currencies

- Codes are not registered anywhere. Each code appears in the input sheet's
  ticker table in the order it first appears in the trades. A six-digit code
  becomes `KRX:` plus the code, so `005930` and `KRX:005930` are one holding.
- The name and currency come from Google Finance. The asset class comes from
  the name and currency: a name containing a fund word (ETF, TRUST, KODEX
  and the like) is an ETF; otherwise a won holding is a domestic stock and any
  other a foreign stock.
- A name, asset class or currency written on a trade row overrides these. It
  is written once, on the code's first row, and carries forward; written again
  on a later row, the later value wins.
- A code Google Finance does not know shows its code as its name. Its
  currency is won when the code is on `KRX:` or `KOSDAQ:`, otherwise dollars.
- The ticker table's target weight and manual price are matched by row
  position. Inserting an earlier-dated trade that changes the order of first
  appearance needs checking.

## Cost and realised gain

- Average cost is a moving average, per code, across all accounts.
- A buy's fee is added to the cost. A sale's fees and taxes are taken from the
  realised gain.
- A sale removes the sold share of the cost (sold quantity over quantity held
  before the sale), in the code's currency and in won. The realised gain is
  the sale's won value less the won cost removed.
- A split adds quantity and leaves the cost unchanged.

## Exchange rates for foreign trades

- A foreign trade's won value uses the rate written on the row.
- With none written, it uses the average rate of the foreign currency held at
  the time (the currency's won cost over its balance).
- Only when there is no exchange record either does it use today's rate. The
  reference model leaves such a trade out of what it can check: its value
  depends on the day the sheet is opened.

## Foreign cash

- Each foreign currency is one balance that carries a won cost.
- Money coming in (an exchange from won, a sale, a dividend) adds its amount
  and its won value.
- Money going out (a buy, an exchange back to won) removes the balance's
  share of the won cost, and the difference between the won value that left
  and that share is a realised FX gain.
- What remains is valued at today's rate.
- So the money made is: unrealised gain + realised gain + dividends and
  interest + FX gain.

## Accounts, asset classes and cash tracking

- Nobody writes a list of accounts or asset classes. The accounts written on
  trades and the asset classes of the holdings are collected on their own.
- Cash is tracked when the trades contain at least one deposit or exchange
  from won. Without one, the template values only the holdings.

## How the calculation sheets compute

- One formula per column, an array formula in its first data row, which grows
  with the rows written. There is no limit on the number of trades.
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
  epoch are summed. The foreign cash won cost uses the same method.
- "Earlier" in those running sums is decided by one order key per row: the
  date's serial number (any time of day dropped) times 100,000 plus the row
  number. So the date comes
  first and the row breaks ties within a day; up to 99,999 rows fit, and the
  key stays at ten digits. No formula compares row numbers alone. The (date,
  row) key cost no measurable time over the row key at 2,000 trades (#4).
  `owlfolio build --sample --shuffle SEED` writes the sample trades in a
  shuffled order, to see the check sheet still match.

## Where the reference model is narrower than the sheet

`owlfolio.reference` is a port of the prototype's `check.py`, kept as it was
except that it runs the trades in (date, row) order, as the sheet does (#33);
it covers what the sample trades exercise. On these inputs it differs from the
rules above, and the sheet follows the rules:

- A trade with a code takes its currency from the code alone (`KRX:` or
  `KOSDAQ:` is won, anything else dollars); a currency written on the row is
  ignored.
- A bare six-digit code is not turned into `KRX:` plus the code, so it is
  read as a dollar code and kept apart from the `KRX:` form.
- A sale of a code never bought raises `KeyError` instead of being counted
  with a warning.
- A split of a foreign code with no rate written and no foreign cash held
  raises `ValueError`, although a split moves no money.

None of these occurs in the sample trades. Bringing the model in line is a
change of its own, after the port.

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
- The time zone cannot be stored in the file. After importing, set it to
  Seoul under File > Settings.
- Opened in Excel or Numbers, Google Finance prices and in-cell charts
  (`SPARKLINE`) show as errors: the template is for Google Sheets only.
