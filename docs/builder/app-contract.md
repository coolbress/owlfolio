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
  - Still version 8, `owl_holding_no_quote` is added (#155), one cell per
    `owl_holdings` row, in its order, so the app never works out "no quote". It
    lies on the holdings calculation sheet (보유 계산 / `Holdings calc`) in
    column AY, outside the block, which keeps its 38 columns. It is read, and
    mirrored on the contract sheet like `owl_holdings`. A "no quote" row is a
    held row valued at 0 because no price could be had anywhere; a row valued
    at a typed price is told by column E of `owl_holdings` (the typed price,
    empty without one), with its day under `owl_manual_price_dates`. The cell
    is 1 on a code held now (quantity above 0) whose currency is known and
    whose price column is 0, and empty on every other row, a sold-out one and
    an unused one included. It is the condition of the settings sheet's note
    `시세 없음: 수동 현재가 적기` / `No price: type a manual price`, on held codes.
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
