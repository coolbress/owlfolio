# The app's contract: names and a version

The phone app finds what it reads and writes by name, never by a sheet's name,
its language or a cell address (#37). The names are defined in
`owlfolio.sheet.sheets.contract` and printed, with what each holds and whether
the app reads or writes it, by:

```bash
uv run owlfolio layout --json
```

The app keeps that output, unchanged, as `app/contract.json`, and builds every
request from it (#164). A pull request that changes the output writes the file
again in the same commit, so the contract and the app change together:

```bash
uv run owlfolio layout --json > app/contract.json
```

`pages / build` stops, and `tests/test_build_templates.py` fails, while the
file differs from the output.

- A value or block the app reads is mirrored on the hidden contract sheet
  (`앱 계약` / `App contract`) by a plain reference to its own sheet, and the
  name points at the mirror. A range the app writes is named where it is, and
  so are the two reads beside `owl_trades`, each trade row's check (version 8
  below).
- The names start with `owl_`, are English, and are the same in every build.
- `owl_contract_version` holds the contract's version; `owl_language` holds
  the build's language, `ko` or `en`; `owl_base_currency` holds the base
  currency every total, cost and profit is in, `KRW`, `USD`, `JPY` or `EUR`,
  written when the template is built (`--base`, which has no default) and
  never changed (#38). The calculations read the base, money shows its
  decimals (`money.DECIMALS`, display only), the headings name it, and a
  code's currency is guessed from its exchange whatever the base. Which
  bases are supported, and which have an example build, is the README's
  table ("Building the spreadsheet"); in a base with no example, numbers
  involving exchanges are checked by the reference model's tests alone.
- Each verdict the app reads (`owl_verdict_*`) holds a code, 1 warn, 2 note,
  3 good, or nothing when there is nothing to judge: the app reads it with
  `UNFORMATTED_VALUE`, and turns a trade type
  word into its code with its own table of every language's words.
- `owl_currencies` is twelve rows, one per currency in the trades, the base's
  first, and stays twelve (#259, decided 2026-12-10). A thirteenth currency and
  later ones have no row there: they get no rate, so the totals count them as
  0, and the dashboard's warning and the currency calculation sheet's A3 name
  them. The app sees nothing of them but the smaller totals.

## The columns of `owl_holdings`

`owl_holdings` is 200 rows by 38 columns, A to AL of the holdings calculation
sheet, and the app reads it by column position (#155). `owlfolio layout --json`
carries the table below as `columns` of that name, by column letter, each with
`about`, `unit` and `empty`; both come from one list in
`owlfolio.sheet.sheets.holding_columns`, and a test fails when the document and
the list differ, when a column of `layout.Hold` inside A to AL has no entry, or
when an entry lies outside the block. No cell moves; rewording an `about` keeps
version 8, while changing a column's meaning, order or number raises it.

- **Rows in use.** A row is in use when column A holds a code; one row for each
  code on the trades, in the order of its earliest trade. A row without a code
  is empty in every column except AB and AJ, which are 0.
- **Held now and sold out.** A code is held now when its quantity (F) is above
  0. A code sold out has an F of 0, a value (L, Q) of 0 and a rank (AB) of 0; its
  gain on sales (X), its income (Y) and its total gain (Z) stay.
- **Order by value.** AB ranks the rows by their value in the base currency
  (Q), 1 the largest, ties in row order; it is 0 on a row with no value.
- **No quote.** The price used (H) is the manual price (E), else Google's live
  price (AF), else the saved price, else 0. A held code of known currency
  valued at 0 for want of a price has `owl_holding_no_quote` 1, a cell for each
  row in this order, outside the block; a code valued at a typed price is told
  by E, not by it, a typed price of 0 included (#536): it is a price, and the
  row is not marked. (A saved price of 0 is a price of 0, and is marked.)
- **Saved price.** AG (price), AH (the day) and AI (the code) are written by the
  app (`owl_saved_prices`). The price is used, in H, only when E is empty, AF
  is not a number, AI is the code in A and AG is a number; AJ is then 1.

"Empty" is whether a row in use can leave the cell empty. The units:

- `text`: text
- `count`: a number of units held
- `code's currency`: money in the currency of column C
- `base currency`: money in the base currency (`owl_base_currency`)
- `fraction`: a share, 0.12 for 12%
- `rate`: a rate into the base currency
- `rank`: a whole number, 1 the first, 0 for none
- `flag`: 1 or 0
- `date`: a date
- `none`: nothing: the column is reserved

| Column | Unit | Empty | What it holds |
| --- | --- | --- | --- |
| A | text | no | the code as written on the trades; a row with a code is in use, one without is empty except AB and AJ, which are 0 |
| B | text | no | the name: the one typed in the settings, else Google's, else the code |
| C | text | yes | the code's currency; empty when it cannot be told |
| D | text | no | the asset class, in the build's language |
| E | code's currency | yes | the manual price typed in the settings; empty without one |
| F | count | no | the quantity held now; 0 for a code sold out |
| G | code's currency | no | the average cost of a unit held; 0 when none is held |
| H | code's currency | no | the price used: the manual price, else Google's, else the saved price, else 0; 0 for a held code of known currency is what `owl_holding_no_quote` marks, a typed price of 0 not |
| I | fraction | yes | today's change from Google; empty while a manual price is typed and without a quote |
| J | fraction | yes | where the price lies between the 52-week low and high, 0 to 1 inside the range; empty while a manual price is typed, without a quote, a low and a high, and when they are equal |
| K | code's currency | no | the cost of what is held now |
| L | code's currency | no | the value: quantity times the price used |
| M | code's currency | no | the value less the cost |
| N | fraction | no | M over the cost; 0 when the cost is 0 |
| O | rate | no | the rate of the code's currency into the base; 1 when it has none |
| P | base currency | no | the cost of what is held now |
| Q | base currency | no | the value: L times O |
| R | base currency | no | the value less the cost |
| S | fraction | no | R over P; 0 when P is 0 |
| T | none | yes | reserved, always empty |
| U | fraction | no | Q over the sum of Q |
| V | none | yes | reserved, always empty |
| W | base currency | no | today's change of the value; 0 without a change |
| X | base currency | no | the gain made on sales |
| Y | base currency | no | dividends and interest received |
| Z | base currency | no | the total gain: R plus X plus Y |
| AA | none | yes | reserved, always empty |
| AB | rank | no | the rank by value Q, 1 the largest, ties in row order; 0 when Q is not above 0 (a code sold out included) |
| AC | code's currency | yes | the 52-week low from Google; empty while a manual price is typed and without a quote |
| AD | code's currency | yes | the 52-week high from Google; empty while a manual price is typed and without a quote |
| AE | text | no | the code as asked of Google |
| AF | code's currency | yes | Google's live price; empty while a manual price is typed and when Google has none |
| AG | code's currency | yes | the saved price, written by the app (`owl_saved_prices`) |
| AH | date | yes | the day the price was saved, written by the app |
| AI | text | yes | the code the price was saved for, written by the app |
| AJ | flag | no | 1 when the saved price is the price used: no manual price, no live price, AI is the code in A and AG is a number; else 0 |
| AK | none | yes | reserved, always empty |
| AL | base currency | no | dividends, not interest, dated from 12 months ago on |

## A typed price

The app writes a typed price to `owl_ticker_settings` column 5 on the code's
row (matched as the sheet matches it: trimmed, without regard to case), and its
date under `owl_manual_price_dates` on that row. It sends `RAW`: the price as a
number, the date as its day number with no time of day, and a code as text (so
`005930` keeps its zeros). With no row for the code, it takes the topmost blank
row: the first row from the top whose cells are all empty (code, name, asset
class, target weight, manual price and date). It reads the table again right
before writing. A sheet without the date's name, an older one, gets the price
only. The first version never writes `owl_saved_prices`.

## When the version goes up

The version is a whole number, `CONTRACT_VERSION`. It goes up by one in the
pull request that:

- removes a name or renames it;
- changes what a name holds: another value, another unit, another order or
  number of columns, a code given another meaning;
- changes a name from read to write or back.

It stays the same when a change:

- adds a name;
- moves a value to another cell or sheet and moves its name with it;
- rewords a name's description without changing what it holds.

An app built for version N reads a workbook of version N; it refuses another
version, or reads it knowing what changed.

## What each version changed

- **8** (#47, ② and ③ on their own sheet):
  - `owl_xirr_note` is added (#541), so the version stays 8: one read cell, the
    dashboard's caption under the annualized return, in the build's language.
    While the first cash flow is less than 365 days before today it says the
    return is not annualized; after that it says it weighs the deposits'
    timing. It is text on a built sheet, never empty. The app's gains screen
    shows it under the figure; a sheet without the name (an older one) keeps
    the app's fixed line.
  - `owl_total_gain` is added (#156), so the version stays 8: one read cell, the
    dashboard's "what was made" card (total assets less money put in, in the
    base currency; 0 without trades). The contract sheet mirrors that card's
    cell and works out nothing of its own.
  - `owl_ticker_settings` (A5:E204), `owl_goal` (I5) and `owl_contribution`
    (I6) move from the input sheet to the settings sheet (설정 / `Settings`),
    from column A, ③ before the codes found. What each holds is unchanged.
    (The first build of version 8 had ③ at L5:L6, after the codes found; the
    move to I5:I6 carried the names with it, so by the rule above the version
    stays 8.)
    `owl_trades` stays on the input sheet, which now holds the trades alone,
    so that a filter by value there hides nothing else.
  - The rule above keeps the version for a move that carries its name; this
    one raises it all the same (#47, decided 2026-12-04),
    while the template is not yet released.
  - Still version 8, `owl_trades` column B, the hidden order, takes a whole
    number from 1 to 99 or nothing, and orders one day's rows (#47 piece
    11a): version 3 had it empty, read by nothing. An app that leaves it
    empty, as before, still writes a valid row, so the version stays 8 (decided
    2026-12-06); only the name's description changed.
  - Still version 8, `owl_trades` column D, the hidden ID (#70), holds text: empty
    (a row the app has not seen yet, or a blank build) or `t` (lower case) and 8
    upper-case Crockford base32 characters (`0123456789ABCDEFGHJKMNPQRSTVWXYZ`,
    no I, L, O or U), as in `tK3M9Q2ZX`. An ID is read without regard to case:
    `tk3m9q2zx` is the same ID, and the sheet's duplicate note (a `COUNTIF`)
    ignores case too. Its cells are formatted as text, so an ID such as `421e24` stays text. The app
    writes it and no calculation reads it. The check column notes, in grey,
    two rows or more that share an ID (a copied row), not a blank one; both
    rows still count. An app that leaves it empty still writes a valid row, so
    the version stays 8; only the name's description changed.
  - Still version 8, two read names are added for each trade row's check
    (#153), one column each, on `owl_trades`' rows in the same order:
    `owl_trade_checks`, the row's message in the build's language, and
    `owl_trade_check_levels`, 1 for a problem, 2 for a note, empty with no
    message. The app reads the code with `UNFORMATTED_VALUE`. By the rule
    above, adding a name does not move the version. Both lie on the input
    sheet beside `owl_trades` (columns Q and S, S hidden), not mirrored on the
    contract sheet, so whatever grows `owl_trades` grows them with it.
  - Still version 8, `owl_kinds` holds all fifteen trade types in the build's
    language, in the type drop-down's order: Deposit, Withdrawal, Buy, Sell,
    Dividend, Interest, Buy currency, Sell currency, Split, Fee, Transfer,
    Return of capital, Merger, Spin-off, Demerger (#229). It stopped at the
    first nine. It holds names alone, no old words. The version stays 8 (decided
    2026-12-08): no app build reads the contract yet (#164 and #176 are open),
    so no app was built against a version 8 workbook with nine.
  - Still version 8, `owl_manual_price_dates` is added (#154), one day or
    nothing per `owl_ticker_settings` row. Its column goes in after the table,
    so `owl_goal` and `owl_contribution` move one right with their cells (J5,
    J6). `owl_ticker_settings` keeps its five columns.
  - Still version 8, `owl_saved_rate_dates` is added (#130), one day or nothing
    per `owl_saved_rates` row, in its order: the day the app saved that row's
    rate. It lies on the currency calculation sheet (통화 계산 / `Currency calc`)
    in column AC, the same row and five columns right of the rate; the sheet is
    hidden and the app finds the cell by name (decided 2026-12-10), so nothing
    after the rate moves. `owl_saved_rates` keeps its two columns. The app sends
    `RAW`, the day as its day number with no time of day, in the sheet's time zone
    (#175). With no day, or one that is not a date above 0, the dashboard says the
    saved rate's day is unknown.
  - Still version 8, `owl_benchmark_change` and `owl_benchmark_name` are added (#48), one
    read cell each, on the lists sheet, naming no index: the change since the first trade
    day of the index chosen for the dashboard's "same period" card, and its name or typed
    ticker. `owl_sp500` and `owl_kospi` stay. `owl_benchmark_change` first held that change
    in the index's own currency (2026-12-12, in the pull request that added it) and now
    holds the number the card shows: in the base currency, converted by the pair's rate
    today over its rate on the first trade day, or in the index's own currency when the
    pair gives no past rate. The version stays 8 (decided 2026-12-12): the name was added
    that day and no app build reads it, as with `owl_kinds`. The two old names are removed
    together when the version goes up for another reason.
  - Still version 8, `owl_holding_no_quote` is added (#155), one cell per
    `owl_holdings` row, in its order, so the app never works out "no quote". It
    lies on the holdings calculation sheet (보유 계산 / `Holding calc`) in
    column AY, outside the block, which keeps its 38 columns. It is read, and
    mirrored on the contract sheet like `owl_holdings`. A "no quote" row is a
    held row valued at 0 because no price could be had anywhere; a row valued
    at a typed price is told by column E of `owl_holdings` (the typed price,
    empty without one), with its day under `owl_manual_price_dates`. The cell
    is 1 on a code held now (quantity above 0) whose currency is known and
    whose price column is 0, and empty on every other row, a sold-out one and
    an unused one included. It is the condition of the settings sheet's note
    `시세 없음: 수동 현재가 적기` / `No price: type a manual price`, on held codes.
    A typed price, 0 included, is not "no quote" (#536): the cell is empty on
    such a row, so a sheet made before that change marks a typed 0 and the app
    still tells it by column E. The version stays 8: the cell's text already
    said "no typed price", and the app reads it as before.
  - Still version 8, `owl_save_rates` is added (#182), the switch for the app's
    saving of rates: one cell on the settings sheet (설정 / `Settings`), J7,
    under `owl_contribution`, with its label in I7. It holds a boolean: `true`
    when the app writes Google's last exchange rates into the sheet
    (`owl_saved_rates`, `owl_saved_rate_dates`), `false` when it does not. The
    app reads it with `UNFORMATTED_VALUE`, which returns `true` or `false`,
    and writes it as a boolean (`RAW`, `true` or `false`). A blank build holds
    `true`, and a sheet without the name (an older one) counts as `true`: the
    app leaves out what a sheet lacks. The cell allows only true or false, and
    no formula reads it: rates already saved are used whichever it holds.
  - Still version 8, `owl_first_day` is the earliest date among the rows the
    totals count (#234): a row left out (a wrong quantity, an unknown
    currency, an exchange left out, a type no word has) no longer sets it. It
    is still one day, or empty, and empty now also when every dated row is
    left out, so the app's home then shows its no-trades view. The app reads
    it as before, so the version stays 8 while the template is not yet
    released; only the name's description changed.
  - Still version 8, `owl_xirr` is not annualized under a year (#290): while
    the first cash flow is less than 365 days before today it holds the plain
    return since then (a fraction, as before), so the app never shows a figure
    the dashboard hides. It is still one fraction, or empty, so the version
    stays 8 while the template is not yet released; only the name's
    description changed. The app's gains screen shows it (#505), with a fixed
    line saying that under a year it is not annualized, until `owl_xirr_note`
    (#541) says which it is.
  - Still version 8, `owl_trade_checks` has one more message (#293), level 1
    in `owl_trade_check_levels`: on a row of a code whose written currency
    differs (trimmed, any case) from the one on the code's bottom row that
    has one, `통화 다름: 다른 줄의 <currency> 로 계산` / `Counted in
    <currency> (other row)`, the currency the code is counted in, upper case.
    The bottom row and a row with no currency are not marked. A name's values
    are not changed, so the version stays 8.
- **7** (#47, no rate is typed):
  - `owl_manual_fx` is removed, with the input sheet's manual-rate cells
    (AC8:AD13). Today's rate comes from Google, Google through the dollar,
    `owl_saved_rates`, then the latest exchange's own rate. No other name
    moves.
- **6** (#47, no rate column):
  - `owl_trades` column K is To account, where a transfer goes (#75): empty,
    and read by nothing yet. It held an optional trade rate; no row holds a
    rate now, and a foreign row is valued at the average cost of its
    currency held, or today's rate when none is held. No name moves.
- **5** (#47, an exchange's row):
  - On a Buy currency or Sell currency row of `owl_trades`, column F (code)
    holds the currency bought or sold, column G (currency) the currency of
    the money paid or received, which must be the base or empty, column H
    the foreign amount as before, and column I (amount) the money paid or
    received, where F was empty, G held the foreign currency and I the rate.
    A row whose money is another foreign currency is left out until #49.
    No name moves.
- **4** (#47, a buy's amount):
  - `owl_trades` column I, the amount, holds a buy's or a sale's executed
    total before fees and tax, where it held the price per share. On a
    deposit, a withdrawal, a dividend or interest it is the amount as
    before; on an exchange it is still the rate. No name moves.
- **3** (#47, the trade row's columns):
  - `owl_trades` has twelve columns, A to L: the date, a hidden order
    column (#72), the account, a hidden ID column (#70), then type, code,
    currency, quantity, price, fee, rate and memo as before. The two hidden
    columns are empty until their tickets fill them; the app leaves them empty.
  - The input sheet's other names keep what they hold and move two columns
    right with it: `owl_ticker_settings` (R:V), `owl_goal` (AC5),
    `owl_contribution` (AC6), `owl_manual_fx` (AC9:AC13).
  - Still version 3, the price per unit (#47) put a column before them, and
    they moved one more with their cells: `owl_ticker_settings` (S:W),
    `owl_goal` (AD5), `owl_contribution` (AD6), `owl_manual_fx` (AD9:AD13).
- **2** (#38, the dollar is no longer a second base):
  - `owl_usdkrw` and `owl_total_usd` are removed. The rate of the largest
    foreign currency held is in `owl_currencies` (its row's rate), and no
    total is kept in a second currency.
  - Every amount described "in won" is in the base currency
    (`owl_base_currency`): `owl_total_assets`, `owl_net_deposits`,
    `owl_div_ytd`, `owl_div_ttm`, `owl_parts`, `owl_goal`,
    `owl_contribution`, and the won columns of `owl_holdings`.
  - `owl_holdings`: column T, the value in dollars, is empty.
  - `owl_currencies`: the base's row comes first; the rate is into the
    base; column F is the value in the base; column G, the value in
    dollars, is empty.
  - `owl_track_cash` counts an exchange out of the base, not out of the won.
- **1** (#37): the first contract.
