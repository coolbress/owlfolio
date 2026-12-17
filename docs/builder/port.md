# How the builder was ported, and what it does not keep

The template's builder came from an earlier private prototype: about 1,800
lines of Python that ran its files with `exec` in one shared namespace. #5
ported it into this package as typed modules, one per sheet, keeping every
cell's value and formula, the sheets' names, order and visibility, the data
validations and the conditional formats identical.

## How identical output is shown

- `tests/data/old_build_digests.json` holds a digest per sheet of the
  prototype's blank and sample templates, made once from its own output and
  never regenerated from this package (`owlfolio.sheet.digest`).
- Each sheet module has a test that builds the sheet alone and compares its
  digest with the stored one. The tests were written first, against an empty
  module.
- `python -m owlfolio.sheet.digest OLD.xlsx NEW.xlsx` compares two whole
  workbooks sheet by sheet.

## Building and comparing

`owlfolio build --lang ko --base KRW --out PATH [--sample]` writes the template
(`owlfolio.sheet.workbook.build_workbook`: every sheet module, then the
finalize step that hides the calculation sheets and trims the views).
`tests/test_workbook.py` checks the whole workbook against the prototype's for
both builds (names, order, visibility, every sheet's digest, the trim, and a
lint that finds nothing); `tests/test_entry_point.py` runs the command itself.

To compare a build with the prototype's file by hand:

```bash
uv run owlfolio build --lang ko --base KRW --out new.xlsx --sample
uv run python -m owlfolio.sheet.digest old-sample.xlsx new.xlsx
```

The sheet lists differ by the hidden `앱 계약`, added by #37
([app-contract.md](app-contract.md)); `거래 내역`, added by #40, was removed
by #47. Every sheet the two share
reports `same` except those changed on purpose since the port (the last
section) and `사용법`, which also leaves out sections (the exception below).

## Where a new word goes

Every word a sheet shows is a key in a table of `src/owlfolio/sheet/labels.py`, read as
`labels.TABLE["key"]`, with the English one under the same table name and key in
`labels_en.py` (or `labels_guide_en.py` for the guide). The Korean words of the larger
sheets live in their own modules of plain `dict` and `tuple` values, and `labels.py` wraps
each table in one line (`DASHBOARD = Words("DASHBOARD", labels_dashboard.DASHBOARD)`), so
a caller never imports the module. A new word goes in the Korean module of its sheet, with
its English twin, and nowhere else:

| The word belongs to | Korean words in |
|---|---|
| the dashboard | `labels_dashboard.py` |
| the input sheet (its headings too) and the lists sheet | `labels_input.py` |
| a calculation sheet: holdings, trades, currency, past rates, past closes, daily or weekly assets, weekly benchmark | `labels_calc.py` |
| the guide | `labels_guide.py` (English: `labels_guide_en.py`) |
| the dividends, performance, short, holdings, currency, check or rebalance sheet; the names of sheets, trade types, fields and asset classes | `labels.py` itself |

A table that is new starts in the module of its sheet; when a module nears the 1000 lines of
the convention (`ci / code-growth` warns), its sheets get a module of their own, wrapped the
same way, and this table says so. A sheet's words move between modules only with the digest
of every built workbook unchanged (the section above), and an app test that reads a word
file by its text (`app/src/Home.test.tsx`, `app/src/tradeTemplate.test.ts`) is changed with
the move (#561).

## The one deliberate difference: the guide's Apps Script sections

The prototype's guide sheet ("사용법") ended with three sections that only
worked with its Apps Script: turning on automatic recording, opening the phone
app, and the script itself, pasted into the sheet one line per row (514 lines).
The port leaves these three sections out (#5, decided 2026-12-01):
copying an Apps Script into the sheet is leaving the product, because the app
creates the sheet and reads and writes it itself.

Everything above them is ported unchanged. Because the guide's whole-sheet
digest can no longer match, `tests/data/old_guide_prefix.json` holds the
prototype guide's digest of the rows above the first left-out section (row
70), made from the prototype's output, and the guide's test compares those
rows and checks nothing is written below them. Since #40 added a line above, the
rows compared end before row 71, and the guide ends at row 69
(`layout.GD_LAST_ROW`) instead of 607.

The port changed no words, so text that refers to automatic recording stayed, and
the guide's "입력 시트는 2,000줄까지 꾸며 두었고" where the input sheet styles 1,000
rows. #50 pieces 7-2 and 7-3 below replaced them.

## Changed on purpose since the port

The stored digests are the prototype's, except where a later change altered a
sheet on purpose; that change stores the new digest and lists its cells in
its pull request.

- #33, calculation in (date, row) order: `거래 계산` (the order key in column
  AB replaces the row number, and every running sum uses it), `입력` (the
  "날짜가 위 줄보다 이릅니다" check and its red highlight are gone, the trade
  table's heading no longer asks for date order) and `사용법` (two sentences
  that asked for date order, inside the rows `old_guide_prefix.json` covers).
- #34, ticker settings matched by code: `입력` (the trade rows lose their
  name and asset class columns, A:L becomes A:J and the check columns M:P
  become K:N; the ticker table R:X, row for row with the holdings sheet,
  becomes a settings table P:T keyed by a typed code with its check in U, and
  the codes found in the trades are listed read-only in W:X), `거래 계산` (the
  name and class pulled from the trade rows, AH and AI, are gone), `보유 계산`
  (AV finds each code's settings row by code, AW holds its target; the set
  name, class and manual price come from that row) and `리밸런싱` (the target
  column F reads the holdings row's AW instead of the input row at the same
  offset). A second change: `입력` (U also flags a settings row with values
  but no code), `리밸런싱` (the footer says the codes are in the order they
  first appear in the trades) and `사용법` (the example and per-type tables lose their
  name column, and seven sentences are reworded for the settings table, inside the rows
  `old_guide_prefix.json` covers). A third change: `입력` (the automatic
  columns K:N, U, W and X fill from their heading cell in row 4,
  `=VSTACK("heading",ARRAYFORMULA(...))`, instead of an array formula in
  row 5, so that sorting the data rows cannot carry a formula away).
- #40, a trade history to read in date order: `거래 내역` is a new sheet after
  `입력`, with its own stored digest (the prototype had none), and `사용법`
  gains one line for it in the sheets table (inside the rows
  `old_guide_prefix.json` covers). No other sheet's cells change.
- #35, US defaults, no automatic `KRX:`: `입력` (N says which form to write
  for a bare six-digit code; U matches codes by trim and upper case alone),
  `거래 계산` (D keys codes the same way), `보유 계산` (AE asks Google Finance
  for the code as written, with no `KOSDAQ:` retry; AV matches settings the
  same way), `환율과 목록` (the colours in the in-cell chart options),
  `리밸런싱` (the rise and fall conditional formats on E9:E19, I23:I72 and
  K23:L72 are gone: a gap to a target and an amount to trade are neither) and
  `사용법` (the two example codes and four sentences, inside the rows
  `old_guide_prefix.json` covers). The rise and fall colours also changed;
  styles are not in the digest.
- #36, the rebalance verdict read from the gap: `리밸런싱` (the buy and sell
  colour on J23:J72 is one rule, the gap in I beyond the tolerance either
  way, instead of two that compared the cell with the words "매수" and
  "매도") and `대시보드` (C16 and D16 count the gaps in I23:I72 less those
  within the tolerance, instead of the verdict words). Both read the
  tolerance as `N(M4)`, so an empty or negative tolerance gives the same
  rows and count as the verdict.
- #36, formulas compare internal codes: `환율과 목록` (H5:I34 is the alias
  table, every language's word for each type beside its code; H14:H22 hold the
  English names, I5:I22 the codes, I4 and H4 the headings; B14 holds `yes` or
  `no`; T5:T16 sum deposits and withdrawals by code), `거래 계산` (C turns the
  typed type into its code; every column that branches on a type compares
  codes), `입력` (N says when a type is a word no language has, and compares
  codes; the type hints on D:I look the code up through INDIRECT; the type
  and currency drop-downs warn instead of refusing, and both write their
  lists into the rule, since Google Sheets drops a list rule that
  reads another sheet), `거래 내역` (B6 shows each code as this language's
  name; a row whose type no language has is no longer listed, where it was
  listed with that word), and `통화 계산`, `보유 계산`, `배당`, `성과` and
  `대시보드` (their type and switch comparisons use codes).
- #61, a code below zero named: `대시보드` (B2, the alert line, gains a last
  part that counts the holdings with a quantity below zero, names the first
  three and says to look for a missing buy row) and `보유종목` (B6:N6 is a new
  merged line under the cards with the same words, empty when no code is below
  zero). The guide has no new row, so `GD_LAST_ROW` stays 69.
- #58, each trade's input row on the history: `거래 내역` (M is a new last
  column, headed `입력 행`, that shows the input sheet's row number of each
  listed trade: B6's formula now ends with the row key, column 13, which it
  already sorted by; M5 holds the heading, and the bar's right text moves from
  L1 to M1 with the wider bar). The number is plain, not a link: a link needs
  the input sheet's id, which the builder does not know before conversion.
- #36, one language a build: `환율과 목록` (the alias table holds this
  language's type names only, H5:I13, so H14:I22 are empty; H4 reads
  `구분 (적는 낱말)`), `입력` (the type drop-down's warning no longer says
  another language's type is calculated: such a word is now an unknown type,
  named in N) and `대시보드` (C15:C20 hold the code 1, 2 or 3 where they held
  `주의`, `참고` or `양호`; the cells' number format shows the code as that
  word, and the three colour rules compare the number).
- #38, the base currency named: `앱 계약` (C1:C2 hold `owl_base_currency` and
  the build's base, `KRW` in every stored build; each mirror after it moves one
  column right, D:CF where it was C:CE, and its name moves with it). No other
  sheet's cells change.
- #38, the calculations read the base: where a formula wrote `"KRW"` to mean
  the template's own currency, it reads `'앱 계약'!$C$2` instead, and nothing
  else changes in those cells. The guess for a code's currency (`보유 계산` C)
  and the dollar's rate (`환율과 목록` B25) still name the won; later parts of
  #38 replace them. The cells changed:
  `거래 계산` (L, M, V, AC:AE, AR:AV, AX, BL), `통화 계산` (A5's list, C5, J5,
  L5, and each slot's live rate W5:W16, now `CURRENCY:<x>` and the base, and
  its rate E5:E16), `보유 계산` (D, the domestic/foreign class) and `통화·환전`
  (D28:E32, the rate trends). The currency list (`환율과 목록` A5:A10), the
  input sheet's currency drop-down and its manual-rate labels list the base
  first; for the won the cells are as before.
- #38, the dollar is no longer a second base:
  - `대시보드` loses the `USD/KRW` market (K3:M4 are a blank part of the strip).
    B8 says the base currency instead of the total in dollars. C18:D18, the
    exchange-rate verdict and its sentence, follow the largest foreign
    currency held (`통화 계산` L3) instead of the dollar.
  - `보유종목` C5 and `성과` C5 say the base currency instead of an amount in
    dollars.
  - `통화·환전`:
    - the bar's right text is reworded;
    - C3:C5 is the base currency card instead of total assets in dollars;
    - I3:I4 and K3:K5 show the largest foreign currency's rate and average
      exchange rate, naming it, instead of USD/KRW and the dollar's average;
    - J8:J15, the value in dollars, are empty.
  - `통화 계산`: G3:G5 (the dollar total and column) are empty, K3:L3 find the
    largest foreign currency held, and A2 is reworded.
  - `보유 계산`: T4:T5 (the dollar value) are empty.
  - `환율과 목록`: A25:B25 (USD/KRW) are empty.
  - `앱 계약`: version 2. The two dollar names are gone, and every mirror after
    them moves two columns left.
- #38, the words name the base: the headings and messages that said 원 or KRW
  name the base (`labels.BASE_MARK`), the same words for the won. Two things
  change in a KRW build:
  - `통화·환전` closes the gap the dollar column left: the share moves from L to
    J (J8:J15) and its bar widens from M:N to K:N.
  - `사용법` C41 and B62 say 외화 (foreign currencies) where they said 달러,
    inside the rows `old_guide_prefix.json` covers.
- #38, a currency guessed only where near certain: `보유 계산` (C ends in the
  guesses of `money.GUESSES`, then none; AP leaves a code with no currency out
  of the closed list), `거래 계산` (C, the type, is empty on a row whose code
  has no currency or on an exchange with no currency written, so every total
  leaves the row out; L no longer makes such an exchange the dollar), `입력`
  (N asks for the currency on such a row; X says a code's currency is unknown
  or guessed), `대시보드` (B2) and `보유종목` (B6) name the codes left out, the
  ones X marks so (an exchange row with no currency is named in N only). No
  value changes while every code's currency is known, as in the samples.
- #38, the base chosen on the command line: `--base` is required, and no
  stored sheet changes. Blank builds in the dollar and the yen have their own
  stored digests, `tests/data/base_build_digests.json`, made from this
  package (`tests/base_digests.py`).
- #95, a rate below 1 readable: outside the won (`money.WHOLE_RATES`) every
  cell showing a rate into the base has a format that gives a rate below 1
  two to six decimals (`[<1]0.00####;#,##0.00`), and the dashboard's exchange
  sentence does the same with `TEXT`. No KRW cell changes; the dollar and yen
  digests are written again.
- #47, the trade row's two hidden columns: `입력` gains B (순서, #72) and D
  (ID, #70), hidden and empty; every input-sheet column from the old B on
  moves right, B to C and C onward by two (trades A:L, checks M:P, ticker
  settings R:V and W, codes found Y:Z, settings AB:AC). Every formula that
  reads the input sheet reads the moved column: `대시보드`, `보유종목`,
  `리밸런싱`, `거래 계산`, `보유 계산`, `통화 계산`. `앱 계약` is version 3.
  Moved back two columns, main's build equals this one cell for cell but for
  the two new headings (B4, D4) and the version (A2).
- #47, the price per unit: `입력` gains N (단가 (자동)), a Buy or Sell row's
  gross over its quantity from `거래 계산`, empty on every other row. Every
  input-sheet column from N on moves one right (checks M:Q, ticker settings
  S:W and X, codes found Z:AA, settings AC:AD), and every formula that reads
  them follows: `대시보드`, `보유종목`, `리밸런싱`, `보유 계산`, `통화 계산`.
  The contract's names move with their cells, so its version stays 3.
  Moved back one column, main's build equals this one cell for cell but for
  the new column's heading formula (N4).
- #47, a buy's amount: on a Buy or Sell row, `입력` I (금액, was 단가) holds
  the total before fees, and `거래 계산` N (the gross) reads it as it is,
  where it multiplied it by the quantity; the price per unit (N) is that
  gross over the quantity. The sample's buys and sales are written as
  their totals, so every checked value stays the same. 단가 becomes 금액 in
  the headings of `입력`, `거래 내역` and `거래 계산`, in two of `입력`'s
  check messages, and in `배당`'s footer. `사용법` says the same in its start
  steps, its field table and its examples, which show totals, inside the rows
  `old_guide_prefix.json` covers. `앱 계약` is version 4.
- #47, an exchange's row: a Buy currency or Sell currency row holds the
  currency bought or sold in `입력` F (종목·외화, was 종목코드), the
  money's currency in G (the base, or empty), the foreign amount in H and
  the won paid or received in I, where it held the rate. `거래 계산` takes
  the row's currency from F (E), leaves its code empty (D), so no holding
  lists a currency, and its kind empty (C) when F is not three letters, is
  the base, G is another foreign currency (#49), or H is not above zero;
  the won moved (R) is
  the amount, and the rate (M) the amount over the quantity. `입력`'s check
  column says which of the three it is; its headings F, G and I say the
  new meanings. The samples' exchanges are written so, every checked value
  unchanged. `사용법` says the same in step 3, an example row and the two
  exchange rows of its field table. `앱 계약` is version 5.
- #47, no rate column: `입력` K (거래 환율) becomes 받는 계좌 (#75): text,
  uncoloured, unchecked and read by nothing; the sample writes no rate in it.
  `거래 계산` I pulls it, M (the rate) is an exchange's own, else the average
  held, else today's; AR (the won added) values only an exchange or money
  arriving with none held, at today's rate, and AS follows it. V (the FX
  gain) is unchanged: money spent now leaves at the average held, so it
  books none but on what is spent beyond the pool (piece 6 of #47). Eight checked values of the sample and two of the
  edge sample move, each listed in its pull request; `검증` holds the new
  ones. `사용법` says so in its field table (H26:H30) and two how-it-works
  rows (B63:C64). `앱 계약` is version 6.
- #47, money out beyond the pool: `거래 계산` AG (the balance turns
  negative), AH (the cost's sign) and AI (the units beyond what is held) are
  new; AR, AS, AT, AW, AX and AE take the sign and the excess's cost, so V
  (the FX gain) books none on the excess. `입력` Q names a withdrawal or a
  Sell currency beyond the pool in red, short enough for its column; the
  guide's "when this happens" table has a new row saying what to check, so
  `GD_LAST_ROW` is 70 and `old_guide_prefix.json` cuts before row 72. AC and
  AD (the balance before and after) are zero within a tenth of a cent of
  zero, not rounded with ROUND. Two checked values of the edge sample move;
  the app contract is unchanged.
- #47, a buy's shortfall: `거래 계산` AJ (the running sum without
  conversions), AK (what earlier buys converted) and AL (the buy's shortfall)
  are new; AC and AD add the conversions, R (the won side) pays the shortfall
  at today's rate, M and P cost it into the stock, AT ends the currency's
  cost there, and V books no FX gain on it. `통화 계산` C adds the shortfall to
  its currency's cash. `입력` Q notes it in grey ("850 USD 오늘 환율로
  환전"), and a guide row says what it means, so `GD_LAST_ROW` is 71 and
  `old_guide_prefix.json` cuts before row 73. No checked value moves: no
  sample buy spends more than is held.
- #47, today's rate: `통화 계산` Z (Google's rate through the dollar), AA (the
  latest exchange's own rate) and AB (its date, when that rate is used) are
  new; E reads the manual rate, the live one (W), Z, the saved one, then AA.
  `대시보드` B2's warning names each currency on an exchange's rate, and
  `통화·환전` E28:E32 show the date where the chart cannot be drawn. The
  manual rates stay until the next piece removes them; the app contract is
  unchanged.
- #47, no rate is typed: `입력` AC8:AD13 (the manual rates, their note and
  labels) are empty, and `통화 계산` E5:E16 no longer read them. `앱 계약`
  loses `owl_manual_fx` and its version is 7. `대시보드` B2's "no rate"
  sentence and the `사용법` row "환율이 0 으로 나온다" no longer send the
  person to ③; the row keeps its place, so `GD_LAST_ROW` stays 71 and
  `old_guide_prefix.json` keeps its cut, with new digests.
- #47, rates shown the way that is 1 or more (`money.rate_way`): `통화·환전`
  I3:L4 (the cards' labels name the pair, their values turn), G9:G14, E19:E23,
  H19:I23, and the trend rows: C:D says "1 USD = 1,400.00 KRW", E is the change
  over three months, F:N the chart; the headings over a rate say "(≥ 1)", and
  the trend's title says so (and "100 JPY" in a won or a yen build). `대시보드` D18's FX sentence names both codes. The app contract is
  unchanged: it reads the currency sheet, whose rates still go into the base.
- #47, the input sheet sorted by date: `입력` carries a filter over the trade
  columns (A4:L1004), whose date button sorts the rows whole; F, G, H, J and K
  are wider by the button (in English also C, G, H and K over their English
  widths), and A2 says to sort there, ahead of its sentence on ② and ③. The
  trade history still stands; the
  pieces after this one remove it.
- #47, the trade history's module gone: `거래 내역` is an empty tab, in its place
  and colour, for one merge; every other sheet is as before. The next piece
  removes the tab, its name and the guide's line on it.
- #47, the trade history tab gone: the workbook has 13 sheets (14 with `검증`),
  `입력` then `보유종목`. `사용법` drops the sheet's line and gains a stuck row,
  거래를 날짜순으로 보고 싶다, after 예전 거래를 중간에 넣었다, which keeps
  the cut row. English `Input` A2 is shorter, so that its sort sentence ends
  11 characters inside what showed of A2 in a window about 1,090 pixels wide
  (counted in characters, not yet seen in Google Sheets).
- #47, ② and ③ on their own sheet: a new tab, `설정` / `Settings`, right after
  `입력`, in the input sheet's colour, holds the ticker settings (A:E, check F),
  the codes found in the trades (H:I) and ③ (K:L), laid out as they were at
  S:AD. `입력` ends at its spacer column R, so a filter by value hides only
  trades; A2 teaches the sort and the filter and names the settings sheet.
  The dashboard's and the rebalance sheet's pointers say 설정 시트. `사용법`
  gains the settings sheet's line in its list of sheets, so it ends at 72; its
  other sentences on ② and ③ still name the input sheet until the next piece.
  The workbook has 14 sheets (15 with `검증`); the app contract is version 8.
- #47, the guide follows the settings sheet: `사용법`'s sentences on ② and ③
  (start step 5, the example note, three stuck rows, 적는 곳, the colours line
  and the top bar) name the settings sheet, and the sorting row says a filter
  by value hides only trade rows. No row moves; the guide still ends at 72.
- #47, the two tables to type first: `설정` has ② (A:F), then ③ (H:I), then
  the codes found (K:L), so that ③ shows in a window about 1,090 pixels wide
  (in Google Sheets it was past the edge). In English ③'s second label is
  `New money (¤)` rather than `Amount to add now (¤)`, in a column 20 wide.
  `owl_goal` and `owl_contribution` move with ③ to I5:I6; the contract stays
  version 8. `리밸런싱` F23:F72, a copy of each code's target weight, is in
  the calculated cells' colour rather than the blue of a cell to type, which
  it had in the old builder. (Changed by #154 below: only ②, and ③'s labels, are
  kept inside that window.)
- #47, cash below zero per currency: `대시보드`'s cash line (C and D of the
  third signal row) warns when any currency's cash on `통화 계산` (C5:C16) is
  below zero, not when the sum of the cash is, and names each such currency
  before the sentence ("KRW, USD 현금이 음수입니다. …"). Below zero means
  below -0.001 (`reference.DUST`), as on the trades sheet; `통화·환전` B6, the
  line on a currency below zero, asks the same, over all twelve currency rows
  (it read the six it lists).
- #47, the unknown-currency alert reads the settings sheet: `대시보드` B2 and
  `보유종목` B6 count and name the codes whose currency is unknown from the
  codes found on `설정` (K5:L204). Since #119 they had read `입력` K5:L204,
  the trade rows' To account and Note, so the alert could not fire.
- #47, cell colours follow the type: on `입력`, only A, C and E have the input
  colour before a type is chosen; F:L take theirs from the type (needed: the
  input colour, amber while empty; optional: a lighter shade; unused: none,
  red once a value is typed in it). The check names the leftmost such value
  ("수량 칸은 비웁니다", one message per column) right after a missing date.
  A2 and `사용법`'s note under the field table say "구분을 고르면 적을 칸에만
  색이 칠해집니다", inside the rows `old_guide_prefix.json` covers.
- #47, the guide column: `입력` R, 입력 안내 / `What to type`, shows in grey
  what the row's type takes in its coloured cells ("금액: 세전 · 수수료·세금:
  원천징수된 세금"), from the word table `labels.FIELD_HELP`; empty until a
  type is chosen. R is 51 wide (62 in English); the spacer and the import
  anchor move from R to S. Nothing outside the input sheet reads R or S.
- #47, the manual price to type: on `설정`, ②'s 수동 현재가 cell is amber
  (`4A3600`, as a needed trade cell) while it is empty and its code's price on
  `보유 계산` is 0, that is, no quote and no saved price; only on a row that
  exists. In English, ③'s label column is 22 wide (was 20), so that
  `Target assets (KRW)` shows whole.
- Fix, a type unused by one type alone: `입력` Q's check named a value in the
  currency or the amount cell on every row, since the test for the one type
  (Split) compared TRUE or FALSE with 0, and in Google Sheets either is greater
  than every number. The test is now `0+` it. The English guide column is 69
  wide (was 62): its two longest lines ran past it.
- #47, the guide inside a narrow window (piece 12a): `사용법` ends at column J,
  A to J 137 wide, inside a window about 1,090 pixels wide (was K, 167). Each
  line's text spans C:J and wraps, and its row is as tall as its lines; the
  tables' cells wrap too. Two lines under the field table (the amount from the
  transaction history; a dividend shown after tax) and two rows of 막힐 때 (the
  check's 통화 모름; rows in the old format) are added, so the guide ends at 77
  and `old_guide_prefix.json` covers the rows above 78. The check column's
  `통화 모름: 통화 칸에 적기` replaces the longer message (#110), on `입력` and
  `설정` and in the alert counts of `대시보드` and `보유종목`. `설정`'s ③ is
  `③ 목표 자산과 넣을 금액 (원할 때만)`.
- #47, the guide in the build's base (piece 12b): start step 3 and the example
  table come from the base (`GUIDE_FX_STEP`, `GUIDE_EXAMPLES`); the won's build
  keeps its rows. The check column's exchange messages and the six-digit code's
  are shortened to fit Q (#110): `외화 코드: 종목 칸에 적기`, `는 외화 아님: 산·판
  외화 적기` after the base's code, `외화끼리 환전: 아직 안 됨`, `KRX:005930 처럼
  (코스닥 KOSDAQ:)`. Two rows of 막힐 때 say what they left out (확인: 외화 코드, …
  외화 아님; 확인: 외화끼리 환전, with #49), so the guide ends at 79 and
  `old_guide_prefix.json` covers the rows above 80. `입력` Q4 and `사용법` change.
- #132 and #136 (#47 piece 13a): `사용법`'s three time-zone lines ask for the
  time zone where the person lives (Seoul only as Korea's), and the stuck row
  `오늘 날짜가 하루 늦다` becomes `오늘 날짜가 하루 어긋난다`; the row
  `종목의 현재가가 0 이다` names the markets Google gives no quote for (TYO:,
  SHA:, SGX:). A yen build adds one sentence to the line under its examples
  (Tokyo stocks take a manual price). No row moves; only `사용법` changes.
- #138 (#47 piece 13b): the dollar's example build (`--base USD --sample`).
  The won's builds do not change.
- #47 piece 14: `통화·환전`'s columns C, D, F, G and L are 15 wide (were 12),
  so the exchanges table holds 7,000,000.00 bought and 13,002,000 spent. The
  average price (`보유 계산` G, `보유종목` E) takes the typed price's format,
  which outside the won shows a price below 1 with its digits (#96); in the
  won's builds the format is the same as before, so only those widths change.
- #146: the Korean template names the FX result 환차손익, not 환차익, as it can
  be a loss: 실현 환차손익 in the headings of `통화·환전` K, `성과`'s monthly
  table, `거래 계산` V and `통화 계산` T, the `검증` row `실현 환차손익 합계`,
  the cards of `대시보드` and `통화·환전`, the exchanges note and `사용법`'s
  calculation row. `성과`'s card reads `환차손익 (실현 + 현금)`, as
  `통화·환전`'s does, to fit B. `통화·환전` K is 14 wide in Korean (12 in
  English), so `실현 환차손익` holds its heading's first line. English builds
  do not change. `대시보드`, `통화·환전`, `성과`, `사용법`, `거래 계산`,
  `통화 계산` and `검증` change.
- #49, the sheet's piece: an exchange between two foreign currencies counts on
  `거래 계산` as `fx_between`, its currency given in L and the one received in
  the new BN (받은 외화), with the amount BO, the received currency's state BP
  to BR, the given cost from everything else BS, the cost carried BT (solved
  for every such row at once) and its weight BU; the cash key places it after
  Buy currency. `통화 계산` lists a currency only received that way and adds
  BO to its cash and BT to its cost; `검증` adds BT to each pool's cost. Only
  `거래 계산`, `통화 계산` and `검증` change; the check column still marks such a
  row until the next piece.
- #49, the check column and the guide: `입력`'s check column drops
  `외화끼리 환전: 아직 안 됨` and marks a code that is its currency
  `종목과 통화가 같음: 하나 고치기`, money that is no currency `통화 모름`, a Sell
  currency between two foreign currencies receiving nothing `금액 필요`, and
  giving more than held `보유보다 … 더 바꿈`. `거래 계산`'s same-day note (BM)
  covers the currency given. `사용법` gains an example row per base and a line
  under the examples; the stuck row `확인: 외화끼리 환전` is
  `확인: 종목과 통화가 같음`, and the overdraw row names 바꿈. The guide ends at 81
  and its cut is at 82. `입력`, `사용법` and `거래 계산` change.
- #49, the edge sample: four rows (5/11 euros into yen, 6/8 half of it back,
  7/6 the rest of the yen to won, 7/13 a code that is its currency, red and
  left out). Its `검증` compares 33 items (was 31: JPY's cash and cost are
  new), and the realised FX gain, the won and euro cash and the euros' cost
  move, each listed in the pull request. No stored digest holds the edge
  sample's sheets.
- #70, the hidden trade ID: `입력` D (hidden, between the account and the type)
  is formatted as text and, in the sample builds, holds `t` and 8 Crockford
  base32 characters on each trade (the same ID follows its trade through a
  shuffle); Q ends with a grey note `ID 중복: 앱이 새 ID 줌` (English
  `Duplicate ID: app renews`) for an ID found on two rows or more, never for a
  blank one, and its grey rule takes that word. `사용법`'s stuck table has a row
  `확인: ID 중복` (English `Check: Duplicate ID`), so the guide ends at 82 and
  its cut is at 83. No calculation reads D. `입력` and `사용법` change, and the
  stored digests of the won, English and other bases' builds with them; the
  app contract's version stays 8.
- #75, the Fee type (piece C1): `입력` (the type drop-down lists `수수료` after
  `분할`; a fee over what is held is named like a withdrawal; the guide column
  and the cell colours follow the type), `거래 계산` (a fee is money out in the
  cash column, takes a withdrawal's place in the cash key, and without cash
  tracking counts as money put in), `환율과 목록` (the alias table gains
  `수수료`, and `주식배당` and `무상증자` read as `분할`; English `Fee`, `Stock
  dividend`, `Bonus issue`) and `사용법` (one example row and one row of the
  per-type table for the fee, so the guide ends at 84 and its cut is at 85).
  The stored digests of the won, English and other bases' builds move with them.
- #75, the cost columns for a return of capital (piece C2, first half): `거래 계산`
  gains columns BV to CC (the cost's running sum, its fill-up so that the cost stays
  above zero, and the base cost's own ratio, logarithm, epochs and sums), and the
  cost and realised-gain columns read them. No type is offered yet, so no figure
  changes. `거래 계산` changes, and its stored digests in the won, English and other
  bases' builds.
- #75, the Return of capital type (piece C2, second half): `입력` offers `자본 반환`
  last (a code is needed; the English type column is 23 wide, was 20), `거래 계산`
  counts it as money in (the cash column, interest's place in the cash key, and
  without cash tracking as money taken out), and `사용법` gains an example row, a
  table row and a grey line, so the guide ends at 87 and its cut is at 88. `입력`,
  `거래 계산`, `환율과 목록` and `사용법` change, and the stored digests of the won,
  English and other bases' builds with them.
- #75, where each held code's shares are (piece C3, first part): `보유종목` gains the
  column O `계좌별 수량` (`By account`), 28 wide, a line such as `일반 30 · ISA 10`
  per held code, empty while the file names one account. The helper column moves from
  P to Q, the title bar and the held section end at O, and the view is cut one column
  further right. `보유종목` changes, and its stored digests in the won, English and
  other bases' builds.
- #75, what a transfer moves (piece C3, second part): `거래 계산` gains columns CD to CF
  (shares moved; what moved in the base, shares at the code's average cost and money
  at its worth; the account it moved to), 0 or empty on every row while the type is
  not offered. `환율과 목록`'s account list also names an account a transfer only
  sends to, `성과`'s accounts count what moved in their net deposits, and `보유종목`'s
  line by account counts the shares moved. No figure changes. Those four sheets and
  their stored digests change.
- #75, one name per account and a short sender (piece C3, third part, first half):
  `거래 계산` trims the account and To account names it pulls, and gains column CG, 1
  where a share transfer takes more than its account holds. `환율과 목록`'s account list
  keeps one name of those that differ only in case. A file that spelled an account
  with and without spaces now counts them as one. Those two sheets and their stored
  digests change.
- #75, the Transfer type is offered (piece C3, last part): `옮기기` / `Transfer` ends
  the type list, and the To account column is used. The check column asks for both
  accounts and for a quantity or an amount above zero, warns of a sender with too few
  shares, and notes a To account no other row names in grey. A row without them moves
  nothing. The guide gains the type's row and a line about the warning. `입력`, `사용법`
  (with its prefix file), `거래 계산` and `환율과 목록` and their stored digests change.
- #75, the type list's order (piece D, first part): Fee, Transfer, Return of capital, as
  decided; Transfer had been added after Return of capital. The drop-down, the guide's
  table and `환율과 목록`'s word table follow. A row holds the type's word, so nothing
  typed changes. `입력`, `사용법` (with its prefix file) and `환율과 목록` and their
  stored digests change.
- #75, the edge sample's new types (piece E, first of two): eight rows from row 29 (a fee,
  a share transfer to an ISA, a return of capital beyond its cost, a reverse split, a buy,
  a demerger, a spin-off and a merger of the spun-off stock) and one settings row. `검증`
  compares 48 items (was 33): four more codes and, where a sample transfers shares, each
  account's quantity and the cost moved; realised gain, won cash and the costs of NVDA,
  000660's quantity and 035420 move. No blank or sample build changes.
- #75, the corporate actions' quantities (piece D, second part): `거래 계산` gains columns
  CH to CK (the old code; the trades' own change; the old shares given up where an action
  applies; the old code's change). The actions are worked out one by one in the
  holdings order (`REDUCE`), so one may act on what an earlier one gave. The quantity
  column adds the shares received; the shares held, `보유 계산`'s quantity, the line by
  account, the transfer warning and the same-day note take off what was given up. The
  types are not offered yet, and cost does not move yet. `보유종목`, `거래 계산` and
  `보유 계산` and their stored digests change.
- #75, the corporate actions' cost (piece D, third part): `거래 계산` gains columns CL to
  CR (the part of the cost left on the old code, its log and whether none is left; what the
  trades alone weigh, in the code's currency and the base; the change of the old code's
  cost in both). The old code's running logarithm and round count the actions, and the
  weighted cost columns add what arrives, worked out one by one (`REDUCE`). `보유 계산`'s
  costs add the old code's change. The reference gives up, and moves the cost of, at most
  all that is held. `거래 계산` and `보유 계산` and their stored digests change.
- #75, the sale's account warning (piece D, fourth part, first of three): `거래 계산` CG marks
  a sale, as it did a share transfer, that leaves its account below zero shares; the check
  column says it in the sale's own words, and the guide's "막힐 때" line covers both.
  `입력`, `사용법` (with its prefix file) and `거래 계산` and their stored digests change.
- #75, the corporate actions' messages and guide text (piece D, fourth part, second of
  three): the check column's red messages and a demerger's grey note, no "unknown currency"
  on such a row, the bare-code hint for an old stock typed as digits, no action on a row
  whose date cannot be read, a Currency drop-down warning
  that names the old stock, three grey lines in the guide and two more points in its
  "막힐 때" line, so the guide ends at 92 and its cut is at 93. The types are not offered
  yet. `입력`, `사용법` (with its prefix file) and `거래 계산` and their stored digests change.
- #75, offering the corporate actions (piece D, fourth part, third of three): the type
  drop-down ends with `합병·종목 변경`, `스핀오프` and `인적분할`, their cells are coloured and
  each has its guide line; the field table gains three rows, so the guide ends at 95 and its
  cut is at 96. The Currency cell loses its drop-down, its column is 17 wide, and the check
  column names a currency with no rate. `입력`'s Amount shows up to eight decimals, in every
  base. `입력`, `사용법` (with its prefix file), `거래 계산`
  (the corporate actions' place in a day) and `환율과 목록` (the type words) and their stored
  digests change.
- #75, the guide's example rows and a reverse split's minus (piece E, second of two): the
  example table gains a transfer, a merger, a spin-off and a demerger in every base, so the
  guide ends at 99 and its cut is at 100. `입력`'s rule of 0 or more covers Amount and Fees
  only: a Quantity below zero can be typed, and the check column says `수량 필요` for a buy,
  a sale or an exchange not above zero, a split of 0, or a Quantity there that is no number.
  `입력`, `사용법` (with its prefix file) and their stored digests change.
- #75, a new stock's currency (piece F): a code with no currency written, none from Google and
  none guessed takes the old stock's, named by its lowest corporate-action row. `보유 계산`
  gains column AX (the currency from the first three), and C reads the old stock's AX where
  its own is empty. `보유 계산` and its stored digests change.
- #153, the check's code for the app: `입력` gains S, `확인 코드` / `Check code`, hidden: 1
  beside a red message, 2 beside a grey one, empty with none. The spacer and the import
  anchor move from S to T. `owl_trade_checks` and `owl_trade_check_levels` name Q and S on
  the trade rows. `입력` and its stored digests change.
- #229, `owl_kinds` holds every type: it names `환율과 목록` H5:H19, one row for each type of
  the drop-down, where it stopped at H13. `앱 계약`'s mirror follows. `앱 계약` and its stored
  digests change.
- #224, a buy or a sale with a wrong quantity is left out: `거래 계산` C and BN give such a
  row no type and no received currency, the new column CS flags it, and the dashboard's
  warning line (B2) begins by counting the flags. `대시보드` and `거래 계산` and their
  stored digests change. Since #428 the same test leaves out an exchange: text in its
  quantity passed `<=0` and reached every sum of the currency. CS and the warning still
  count buys and sales only. `거래 계산` changes in the three digest files.
- #150, every currency on `통화·환전`: the tables keep their rows (their count is
  `layout.CV_ROWS`, no longer the app's currency list's). With more currencies than
  that, the last row of the by-currency table (B14:J14) and of the exchanges table
  (B23:M23) is `그 밖`: the first sums the value and the share, the second what was
  spent and received and the two FX gains, and their other cells are empty. With no
  more, the cells show what they did. `통화·환전` and its stored digests change.
- #154, the manual price's date: `설정` gains F, `가격 날짜 (수동 현재가)` / `Price date
  (manual price)`, 16 wide, a date or empty, named `owl_manual_price_dates` and read by no
  calculation. ②'s check moves to G, ③ to I:J (`owl_goal`, `owl_contribution` with it) and
  the codes found to L:M; the contract stays version 8. The check asks for a code on a row
  with a date alone, and says nothing of a price with no date. Decided 2026-12-08: ③'s
  values may end past a window about 1,090 pixels wide, where #47 kept them inside it,
  rather than narrow ②'s columns; in English they need about 1,200 (estimated from the
  2026-12-05 measurement). `설정`, and `대시보드`, `보유종목` and `리밸런싱` where they read
  the moved cells, and their stored digests change.
- #156, `owl_total_gain`: one more read name, mirrored on `앱 계약` from the dashboard's
  "what was made" card (H7); the contract stays version 8. `앱 계약` and its stored digests
  change.
- #93 (first piece), a minor unit from Google Finance: `보유 계산` takes the currency from
  `money.MINOR_UNITS` (`GBX` to `GBP`, `ZAC` to `ZAR`, `ILA` to `ILS`; an exact, case-sensitive
  match, any other answer unchanged; the units are the ones read in Google Sheets on
  2026-12-09), in AX, and divides the live price (AF) and the 52-week low and high (AC, AD)
  by the unit's count, 100, whatever currency the row writes. `보유 계산` and its stored
  digests change.
- #93 (second piece), a minor unit typed in the Currency cell: `입력`'s check column says
  `GBX: 통화 GBP, 금액도 GBP 로 적기` / `GBX: use GBP, amount in GBP` (red; one per unit
  of `money.MINOR_UNITS`, trimmed, upper or lower case), before `환율 없는 통화`. The row's place in the totals does not change. `입력` and its
  stored digests change.
- #130, the saved rate's day: `통화 계산` gains AC, `저장된 환율의 날짜 (스크립트)` / `Day of
  saved rate (script)`, a date or empty, named `owl_saved_rate_dates` (decided 2026-12-10:
  five columns right of the rate, so Z to AB stay where they are), and AD, AE, which hold the
  day of the saved rate when it is the rate used, and 1 when it is used and its day is not a
  date above 0. `대시보드`'s warning names the currency and the day (`GBP 환율을 못 가져와
  2026-12-01 에 저장한 환율로 계산합니다.`; with no day, `(날짜 모름)`), after the exchange's
  line. The guide's `환율이 0 으로 나온다` / `A rate shows 0` entry says what a sheet-only
  user can do and that the app keeps the last rate; it is above row 100, so
  `tests/data/old_guide_prefix.json` is recorded again. The contract stays version 8. `통화
  계산`, `대시보드` and their stored digests change, in the three digest files.
- #155 (first piece), the "no quote" mark: `보유 계산` gains AY, `시세 없음\n(앱이 읽음)` /
  `No quote\n(read by the app)`, one array formula in AY5 reaching the sheet's end: 1 on a code
  held now (quantity above 0) of known currency whose price (H) is 0, else empty. It is named
  `owl_holding_no_quote` (200 rows, one column, read, mirrored on `앱 계약`); no existing formula
  changes and `owl_holdings` keeps 38 columns; the contract stays version 8. `보유 계산`, `앱
  계약` and their stored digests change, in the three digest files.
- #155 (second piece), what each column of `owl_holdings` holds: no sheet changes, so no
  stored digest does. `owlfolio layout --json` gains `columns` on `owl_holdings` (one entry
  per letter A to AL: `about`, `unit`, `empty`), from the one list in
  `sheets/holding_columns.py`, which `docs/builder/app-contract.md` tables; `owl_holdings`'s
  own description is reworded. T, V, AA and AK are listed as reserved and empty. The
  contract stays version 8.
- #182, the saved-rates switch: `설정` gains I7, `환율 저장: 앱이 구글의 마지막 환율을 이
  시트에 저장해 둡니다. false 면 저장하지 않습니다` / `Save rates: the app keeps the last
  exchange rates Google gave in this sheet. false stops it` (wrapped; row 7, also the ticker table's third row, is 80 high), and
  J7, `true` in every build, a list of `TRUE,FALSE` that refuses other values. It is named
  `owl_save_rates` (write, one cell); no formula reads it. The guide's `환율이 0 으로 나온다` /
  `A rate shows 0` entry says where the switch is and what false does; it is above row 100,
  so `tests/data/old_guide_prefix.json` is recorded again. The contract stays version 8.
  `설정`, `사용법` and their stored digests change, in the three digest files.
- #269, a test that is already TRUE or FALSE is the `IF`'s condition: in `입력` Q's check
  message, the rate lookup of the `unrated` test reads `IF(fx, money, typed)` where it read
  `IF(fx>0, …)`, which Google Sheets takes as TRUE on every row. A Currency typed with spaces
  around a listed code (` USD `) on a row that is not an exchange now gets `환율 없는 통화` /
  `No rate: check Currency`, as the calculation gives it no rate. The `bool-number` lint now also
  reports `((a)+(b)>0)>0`. Only `입력` / `Input` and its stored digests change, in the three
  digest files.
- #263 (decided 2026-12-10), a manual price that is a date: in `설정`'s check column
  (the ticker table), `ISDATE` on the row's manual price comes first and says
  `수동 현재가가 날짜 같음` / `Price is a date`, on a row with a code or
  without. The cell is not given an input rule, so a pasted date is caught as well. On rows 5 to
  7 ③'s labels, two columns to the right, stop a note running over into empty cells, so the
  check column (G) is 23 wide in Korean (it was 18) and every Korean note shows whole. In
  English it stays 18, the limit of the window the two tables were fitted to (`WIDE`), and the
  note is 15 characters; `Code not in your trades` stays longer than the column. Only `설정` /
  `Settings` and its stored digests change, in the three digest files.
- #299 (decided 2026-12-10), the rebalance table's rows: `보유 계산` gains AZ (the code's row
  in the table: held now or given a target, in holdings order, else 0), BB (weight in the
  total less the target), BC (what the code lacks at the total plus the new money) and BD
  (the distance from the target). `리밸런싱`'s code table takes its rows through Q (the
  holdings row of the n-th such code, which replaces the distance column), so a code sold out
  with no target takes no row; B4, C4, G4:G5, I4:I5, D9:D18 and M's denominator read the
  holdings columns, all 200 slots, not the table's 50 rows, and each row's gap (I) and need
  (P) are BB and BC of its code; the footer (B73) leads with how many codes are not in the
  table when more than 50 qualify, in the alert colour (through INDIRECT). `대시보드`'s
  rebalancing line counts BB's gaps. `보유 계산`, `리밸런싱` and `대시보드` and their stored
  digests change, in the three digest files.
- #259 (decided 2026-12-10), the currencies past the twelve rate slots: `통화 계산`'s A3 names
  the codes listed from row 17 on, which have no rate and count as 0, in the alert colour,
  and `대시보드`'s warning (B2) names them right after the rows with a wrong quantity
  (`총자산에 넣지 못한 통화 (통화는 12개까지 계산합니다): SEK, DKK.` / `Not in the total
  assets (12 currencies at most are counted): SEK, DKK.`); both are empty with twelve or
  fewer. The slots and `owl_currencies` stay at twelve. `통화 계산` and `대시보드` and their
  stored digests change, in the three digest files.
- #258 (decided 2026-12-10), the currencies' order in the views: `통화 계산` gains AF, `보이는
  순서 (기준 다음 큰 순)` / `Shown order (base, then largest)`: 1 for the base whatever its
  value, then the foreign currencies by value in the base (F), largest first, equal values in
  list order. Its rows stay in list order, so `owl_currencies` (A:H) and the rates written
  beside the rows by position do not move, and the contract stays version 8. `통화·환전`'s
  by-currency table (B9:J14), exchanges table (B19:M23) and rate trend table (B28:N32), and
  `대시보드`'s currency block (G23:J27), read each row through AF (INDEX and MATCH) instead of
  by position. The last row's `그 밖` / `Other` holds those ranked sixth and after, so the
  smallest, named largest first, and its sums are SUMIFs over AF. `통화 계산`, `통화·환전` and
  `대시보드` and their stored digests change, in the three digest files.
- #234 (decided 2026-12-10), the first trade day: `환율과 목록`'s B22 (`owl_first_day`) is the
  earliest date among the trade rows that have a type in `거래 계산` (C), so a row left out of
  the totals (a wrong quantity, an unknown currency, an exchange left out, or a type no word
  has) does not set it, and the index
  comparisons (B19:B20) and `성과`'s "since" day start at the first counted trade. The
  contract's description of the name says so; it holds the same kind of value, so the version
  stays 8. Only `환율과 목록` and its stored digests change, in the three digest files.
- #290 (decided 2026-12-10), the annualized return under a year: while the first cash flow
  (the earliest `거래 계산` AO day whose W is not 0) is less than 365 days before today,
  `환율과 목록`'s B18 (`owl_xirr`) holds the plain return since then, not XIRR: the gain
  (total less net deposits) over all the money put in (the negative W summed), so a
  withdrawal does not shrink the base; empty when nothing went in. From 365 days on, XIRR as
  before. The captions under the card, `대시보드` L8 and `성과` G5, say
  "1년 미만: 연환산하지 않음" / "<1 year: not annualized" in that case (the English
  shorter than the issue's "Under a year: not annualized", which is wider than the card).
  `환율과 목록`,
  `대시보드` and `성과` and their stored digests change, in the three digest files.
- #293 (2026-12-10), rows of one code with different currencies: `입력`'s check column
  (Q) marks, in red (level 1), a row of a code whose Currency, trimmed and in upper case,
  differs from the code's written currency (`보유 계산` AU, the bottom row that has one):
  `통화 다름: 다른 줄의 GBP 로 계산` / `Counted in GBP (other row)`. Exchanges, corporate
  actions and rows with no currency are not marked; it comes after every row-level red
  message and before the minor-unit, no-rate and money messages. Only `입력` and its
  stored digests change, in the three digest files.
- #285 (decided 2026-12-10), a buy's amount is the total before fees and tax, as a sale's
  is and as the app's form says: words only, nothing is worked out differently. `입력`'s
  guide line for 매수 says "수수료·세금 빼기 전 총액" / "total before fees and tax"; the
  amount heading (I4) says "금액\n(매매: 수수료·\n세금 전)" / "Amount\n(buy, sell:
  before\nfees and tax)", still three lines in the 56-high heading row, its column widened
  for the middle line beside the filter button (17 to 20; English 23 to 24); `사용법`'s start
  step 2 and its type table's buy and sell row say the same. `입력` and `사용법` and their
  stored digests change, in the three digest files and `old_guide_prefix.json` (its
  `before_row` stays 100: no guide row is added).
- #289 (decided 2026-12-10 from candidate samples seen in Google Sheets on a computer and a
  phone), a needed cell
  and an optional one look different: on `입력`, a needed, filled cell (and the date,
  account and type cells, which every row needs) is `1E4470`, an optional cell `132132`,
  where both were navies no one could tell apart (`0B1B2E`, `07121F`). Amber, the ground
  and red stay; other sheets' input cells keep `0B1B2E`. `사용법` gets one line after the
  one on the type's colouring, saying what each colour means, so `GD_LAST_ROW` is 100 and
  `old_guide_prefix.json`'s `before_row` 101. Digests hold no colours: only `사용법`'s
  stored digests change, in `old_guide_prefix.json`, `english_build_digests.json` and
  `base_build_digests.json`.
- #300 (decided 2026-12-10), the dashboard's warning line (B2:O2, one row, no wrap) shows
  the first warning that applies whole and ends with how many more there are: `외 2건: 맨
  아래 경고 전체에 모두 있습니다.` / `2 more below.` (the English pointer was cut at O
  after a long first warning, seen in Google Sheets 2026-12-11). Each
  kind of warning has a cell of its own on `환율과 목록` (B27:B35, in the line's old order),
  and B26 joins them as the line used to: `owl_warning` now names B26, so the app still
  reads every warning in full. The dashboard's new bottom rows (44 to 53, `DASH_LAST_ROW`
  53) list the warnings that apply, one a row, under `경고 전체` / `All warnings`, which
  shows only when there is one; the dashboard is trimmed below row 53, not 42. `대시보드`,
  `환율과 목록` and `앱 계약` change in the three digest files.
- #301 (decided 2026-12-10), a price that is not a live quote is marked on its row:
  `보유종목`'s G (`오늘` / `Today`) shows `수동 현재가` / `Manual price`, with the settings
  sheet's price date as `yyyy-mm-dd` when one is a date, or `저장 시세` / `Saved price`,
  in place of today's change, which such a row does not have. The words are grey; only a
  number there is coloured as a rise or fall. G is 27 wide (English 30), was 9, for
  `Manual price 2026-12-31`; the price (F) keeps its cell, format and width. `사용법` gets
  one stuck row saying what the mark means, so `GD_LAST_ROW` is 101 and
  `old_guide_prefix.json`'s `before_row` 102. The manual price's date is read by that mark
  only, as words (#154's "stored and shown only" holds). `보유종목` and `사용법` change in
  the three digest files and `old_guide_prefix.json`.
- #347, first part (decided 2026-12-11), `보유종목`'s columns put what says how a holding
  is doing first: B name, C value, D return, E gain, F today (or the #301 mark), G share
  bar, H gain bar, I 52-week position, J last three months, K class and currency,
  L quantity, M average cost, N cost (new, `매입원가 (¤)` / `Cost (¤)`), O price,
  P by account; the helper column is R (was Q). The name column is 18 wide (was 24). The
  cards, the warning line and the rows stay; the largest-code card reads the value in C.
  The sheet is trimmed beside column R. `보유종목` changes in the three digest files.
- #347, first part continued (decided 2026-12-11), `보유종목`'s seven cards and its table
  title go; row 2 is the heading row and row 3 a totals row: `합계 · N종목` /
  `Total · N codes` (B3), then the cards' sums of `보유 계산`: value (C3), return (D3),
  unrealized gain (E3), today's change (F3) and cost (N3), in bold, return to today
  coloured as a rise or fall. Rows 1 to 3 are frozen. The warning line is row 4 (B4:P4,
  was B6:N6), outside the frozen band; the 40 held rows are 5 to 44 (were 9 to 48) and
  the sold-out table, still at a fixed place below them, 49 to 58 (was 53 to 62), so the
  sheet is trimmed below row 58. Largest code, realized gain and dividends stay on the
  dashboard. `보유종목` changes in the three digest files.
- #347, second part (decided 2026-12-11), `보유종목`'s sold-out table starts right under
  the last held code. Rows 5 to 57 are one block: each row's role is in column S (black
  on black, like R; S2 holds the held codes shown, at most 40, S3 the sold-out ones, at
  most 10). With N held codes, rows 1 to N of the block are the held codes, row N+1 is
  blank, N+2 the title `다 판 종목` / `Sold out`, N+3 its headings, then the sold-out
  codes; with none sold out the title and headings show nothing. A sold-out row shows
  B name, C total (realized gain plus dividends, a number), E realized gain (a number),
  F dividends (words, as `#,##0` or `-`); its headings are `종목 · 합계 · 실현손익 · 받은
  배당` / `Code · Total · Realized · Dividends`, without `(¤)`. The title and heading
  rows are coloured by conditional formats on S (title orange and bold; headings grey
  and bold on the heading colour), which come before the sign rules; a sold-out row's C
  and E take the held table's rise and fall colours, F stays white. The share and gain
  bars scale over the held rows only. The note on row 58 (B58:P58) ends with what sold
  out means. The sheet is trimmed below row 58 and beside column S. `보유종목` changes in
  the three digest files.
- #303, first part (decided 2026-12-11), `입력`'s Currency and Amount headings say that a
  merger, a spin-off and a demerger use them otherwise: `통화 (돈의 통화; 합병 등: 옛
  종목)`, `금액 (매매: 수수료·세금 전; 합병 등: 주식 수·비율)` / `Currency (of the money;
  mergers etc.: old stock)`, `Amount (buy, sell: before fees and tax; mergers etc.:
  shares, ratio)`. The heading row is 71 high (was 56), 75 in English (was 60), and in
  English the Currency column is 20 wide (was 17) and the Amount column 25 (was 24). No
  column moves. `입력` changes in the three digest files.
- #303, second part (decided 2026-12-10), `입력`'s check message and guide follow the note
  column. The helper columns move: the check message from Q to M (`확인` / `Check`), the
  guide from R to N (`입력 안내` / `What to type`), the name from M to O, the price per
  unit from N to P, the settled amount from O to Q and the realized gain from P to R. The
  hidden check code stays in S and the anchor in T. Each column keeps its width. The row-3
  note `자동 확인` / `Automatic check` stays over the first automatic column, M.
  `owl_trade_checks` now points at M (was Q). `owl_trade_check_levels` still points at S.
  The app reads both by name, so the contract does not change. `입력` changes in the three
  digest files.
- #342 (decided 2026-12-11), the dashboard's warning line puts the count before the first
  warning when there is more than one: `경고 2건 (맨 아래) · ` / `2 warnings · `, then the
  first warning whole. The trailing `외 N건: 맨 아래 경고 전체에 모두 있습니다.` / `N more
  below.` goes. English drops the pointer: with `(below)` the longest first warning that
  can have more after it ("More was sold than bought" naming three long codes) ran past O.
  The bottom list's first six rows are 68 high (were 26), for the two kinds with a sentence
  per currency, which run to five lines and can only land there; the last three stay 26.
  `owl_warning` is unchanged. `대시보드` changes in the three digest files.
- #360 (decided 2026-12-11), the warning gains a second kind, right after the rows left out
  for their quantity: the input rows whose check says `금액 필요` / `Amount needed`,
  counted from the check column (`금액이 없어 합계가 모자란 거래: 2줄. 입력 시트에서 금액
  필요 줄의 금액을 적으세요.` / `Short in the totals, no amount: 2 row(s). Fill in the rows
  marked Amount needed on the input sheet.`). Such a row still counts, as 0. The kinds'
  cells on the lists sheet run to B36 (were B35), the dashboard's bottom list gains a row
  (it ends at 54), and its first seven rows are 68 high (the per-currency kinds are now 6th
  and 7th). `대시보드` and `환율과 목록` change in the three digest files.
- #306 (decided 2026-12-11), the English note for a settings code that is in no trade is
  `Not in trades` (was `Code not in your trades`), so it fits the check column (G, 18 wide)
  on rows 5 to 7; `Not in your trades` was still wider than the column. Every note of the
  column now fits in both languages. Only the English `Settings` changes, in the English and
  base digest files.
- #366 (decided 2026-12-11), the no-rate warning sets the Guide row's title between single
  quotes, and the Korean adds 항목 (`환율을 못 가져온 통화가 있습니다. 사용법 시트의
  '환율이 0 으로 나온다' 항목을 보세요.` / `No rate for a currency: see 'A rate shows 0' on
  the Guide sheet.`). A single quote needs no escaping inside the formula's double-quoted
  string. `환율과 목록` changes in the three digest files.
- #365 (decided 2026-12-11), a warning alone on the dashboard's line fits before O. The
  currencies past the rate slots name three, then how many more (`SEK, DKK, NOK 외 2개.` /
  `SEK, DKK, NOK and 2 more.`), in the warning's cell, so on the line, the bottom list and
  `owl_warning`; the currency sheet's own note (A3) still names every one. The English
  unknown-currency warning ends `(their cash too). Type the currency on the input sheet.`
  (was `(their cash movements too). Type the currency on one row of each on the input
  sheet.`), on the dashboard and the holdings view. `환율과 목록` changes in the three
  digest files; the English `Holdings` too.
- #372 (decided 2026-12-11), the no-amount warning also counts a money row the totals take
  in with a blank Amount whose check shows an earlier message (no code, a wrong Order number,
  a value in a cell its type does not use). The trade calculation flags such a row in a new
  column, CT (`금액 없는\n앞선 줄` / `No amount,\nearlier check`), and the warning adds its
  sum to the count of `금액 필요` marks, so no row is counted twice. The money types are
  Deposit, Withdrawal, Buy, Sell, Dividend, Interest, Buy currency, Sell currency, Fee and
  Return of capital; a transfer, a split and a corporate action are not flagged. The words do
  not change. `거래 계산` and `환율과 목록` change in the three digest files.
- #385 (decided 2026-12-12), a row below the trades block, where the app writes nothing, is
  to be moved in. The input sheet's note for more rows says `'위에 행 1개 삽입'` /
  `Insert 1 row above` (was `'아래에 행 1개 삽입'` / `Insert 1 row below`): a row inserted
  above the block's last row is inside the named ranges, which grow with it. A repeated ID
  on a row below the block (its row after the anchor cell `O1004`, which moves down with an
  inserted row) shows the new grey note `ID 중복: 거래 구역 안으로 옮기기` /
  `Duplicate ID: move into block` (each fits the check column's 252 pixels, which the
  longer first wording did not); inside the block the note stays
  `ID 중복: 앱이 새 ID 줌` / `Duplicate ID: app renews`. `입력` / `Input` changes in the three
  digest files.
- #388 (decided 2026-12-12), the guide's `확인: ID 중복` / `Check: Duplicate ID` entry names
  both notes, as the check column shows them, and what to do for each: inside the trades
  block the app gives the copy a new ID the next time it opens; a row copied below the
  block, which the app cannot write to, is moved into an empty row of the block. The entry
  stays one row, so the guide's rows and `GD_LAST_ROW` do not move. `사용법` / `Guide`
  changes in the base and English digest files, and `old_guide_prefix.json` is recorded
  again (the entry is above row 102); the Korean won's `old_build_digests.json` keeps the
  old builder's guide digest.
- #48 piece 1 (decided 2026-12-12), the dashboard's market strip (rows 3 and 4) shows the
  indexes of `owlfolio.markets`: S&P 500 and NASDAQ, then the base's own (KOSPI for the won,
  Nikkei 225 and TOPIX for the yen, Euro Stoxx 50 and DAX for the euro, the Dow for the
  dollar; the won has no KOSDAQ, as Google Finance gives no quote for it and no ETF stands
  in for it), then the rate of the largest foreign currency held against the base, blank
  when none is held. Each index shows a name over a price and its change since the previous
  close (`changepct`); the rate shows the pair's name, the sheet's rate and a change made from
  the last two closes of Google's `CURRENCY:` pair, put on that rate, blank when the pair
  gives fewer than two closes; the 90-day chart, the change over 90 days and the label `시장, 최근 3개월` /
  `Market, last 3 months` are gone. `대시보드` / `Dashboard` changes in the three digest files.
- #48 piece 2 (decided 2026-12-12), the dashboard's "same period" card compares with an index
  the person picks: the card's number is that index's change since the first trade day, in
  the index's own currency, and the line under it (`N8:O8`) is the choice, a drop-down
  holding S&P 500 until changed. Its list is written into the rule (a list taken from a range
  on another sheet is dropped when Google Sheets imports the file): S&P 500, NASDAQ, Dow, VT,
  KOSPI, Nikkei 225, TOPIX, Euro Stoxx 50, DAX, CAC 40, from `owlfolio.markets`. A ticker
  typed by hand is kept (the rule shows no error) and used as it is; an empty cell counts as
  S&P 500. The lists sheet holds the table of names and tickers (`X5:Y14`), the chosen
  index's change (`B37`, name `owl_benchmark_change`) and its name or typed ticker (`B38`,
  `owl_benchmark_name`); both names are new and read-only, `owl_sp500` and `owl_kospi` stay
  and `CONTRACT_VERSION` stays 8. The performance sheet's fourth card shows the same change
  with the name under it, in place of the S&P 500 with the KOSPI under it. The labels
  `같은 기간 S&P 500` / `S&P 500, same period` and `KOSPI ` are replaced on the dashboard and
  performance sheets by `같은 기간 지수` / `Index, same period`. `대시보드`, `환율과 목록`,
  `성과` and `앱 계약` / `Dashboard`, `Rates and lists`, `Performance` and `App contract`
  change in the three digest files.
- #48 piece 3 (decided 2026-12-12), the chosen index's change is shown in the base currency:
  the index's price now over its close on the first trade day, times the rate of the pair
  `CURRENCY:` plus the index's currency plus the base today over its close on the first day
  (`B40`; 1 when the index is quoted in the base). The index's currency is the list's third
  column (`X5:Z14`), or, for a ticker typed by hand, guessed from its exchange as a holding's
  is (`money.guess_formula`, `B39`). When the pair gives no rate, or the currency is unknown,
  the change stays the index's own and `B41` names its currency (`USD 기준` / `in USD`, or
  `통화 모름` / `currency unknown`). The card's label reads `같은 기간 · KRW 환산` /
  `Same period · converted to KRW`, with no suffix when the index is in the base; the
  performance sheet's fourth card puts the same words after the name. No table of ETFs
  stands in for an index with no past close: every listed index gives one, and a typed
  ticker with none shows no change. The guide's `성과` / `Performance` line says the index is
  the price change without dividends. `owl_benchmark_change` holds the card's number and the
  version stays 8 (see `app-contract.md`). `대시보드`, `환율과 목록`, `성과` and `사용법`
  change in the digest files and `old_guide_prefix.json` is recorded again.
- #48 piece 4 (decided 2026-12-12), the dashboard's exchange-rate line (the fourth row of
  "worth a look") and the currency sheet's rate cards (`I3:I4`, `K3:K4`) follow the foreign
  currency the person picks, not only the largest. The pick is a drop-down at the right end
  of the "worth a look" rule (`M14:O14`, label `환율 줄의 외화` / `Rate currency` in `K14:L14`):
  `자동 (가장 큰 외화)` / `Auto (largest foreign currency)` first, then the currencies the
  build lists but the base. The list is written into the rule, as a range on another sheet is
  dropped on import into Google Sheets, so it holds every currency the build lists, held or
  not; a pick that is not held (never bought, or sold out), Auto and an empty cell give the
  largest. The currency sheet's `L2` (`고른 외화`; `L3` is the largest, `TOP_FOREIGN`) holds
  the result and the two views read it. The market strip's rate keeps the largest foreign
  currency, and the currency sheet's table still lists every currency. `대시보드`, `통화 계산`
  and `통화·환전` / `Dashboard`, `Currency calc` and `Currencies` change in the three digest
  files. No contract name changes.
- #48 piece 5 (decided 2026-12-12), the dashboard's total-assets card shows today's total in
  another currency. Under the total, `B8:C8` keeps `기준 통화 KRW` / `Base currency: KRW` and
  `D8:E8` is a drop-down (`VIEW_CURRENCY`): `다른 통화로 보기` / `View in another currency`
  first (nothing added), then the currencies the build lists but the base, written into the
  rule for the same reason as piece 4. A pick puts `총자산  ·  ≈ 70,000 USD (오늘 환율)` /
  `Total assets  ·  ≈ 70,000 USD (at the rate today)` on the label, the total divided by that
  currency's rate in the base, with no decimals for the currencies the money module gives
  none (KRW, JPY) and two for the rest. Cost, money in and profit are not converted.
  `대시보드` / `Dashboard` changes in the three digest files. No contract name changes.
- #48 piece 5, any currency of the list (decided 2026-12-12): the rate the label divides by
  is `통화 계산` / `Currency calc` `O2` (`VIEW_RATE`, titled in `N2`), not a look-up among
  the held currencies' rates, which left a currency not held without one and the label bare.
  It is the rate the sheet already uses when the pick is held, else Google's rate today for
  the pick against the base (`GOOGLEFINANCE("CURRENCY:" & pick & base)`). It is empty, and
  the label adds nothing, for the placeholder, for the base, and when no rate could be had.
  The exchange-rate line's drop-down is not changed. `대시보드` and `통화 계산` / `Dashboard`
  and `Currency calc` change in the three digest files.
- #398 (decided 2026-12-13), on `입력` / `Input` the automatic columns M to S are each one
  array formula in their heading cell (row 4) and a value in a cell of its result area keeps
  it from spreading: the heading shows an error and the column is empty. `M3` now reads
  `자동 확인 · 입력·붙여넣기 금지` / `Automatic · do not type or paste` (it was `자동 확인` /
  `Automatic check`, entry above), and `N3` (`BLOCKED_NOTICE`, red) names the blocked columns,
  `막힌 자동 열: M, O. 그 열의 4행 아래 칸에 든 값을 지우세요.` / `Blocked automatic columns:
  M, O. Clear the cells below row 4 in each.`, the hidden one as `S (hidden)`; it is empty
  while none is blocked. Both are on row 3, above every result area, and row 2 stays empty so
  that its line of text still runs on to the right. The app does not read `N3`, and no
  contract name is added. `입력` / `Input` changes in the three digest files.
- #407 (decided 2026-12-13), English words that were cut off in Google Sheets are shorter, no
  column is wider and no Korean word changes. `Input` `M3`: `Auto · do not type or paste`.
  `Dashboard`: `N6` `Same period · in KRW` for a converted index as for an unconverted one (the
  currency is the number's either way) and `Same period · currency?` for an unknown currency,
  `D8` `Another currency`, `F8` `Buys - sells - income` (interest is taken off too), and the
  currency line `Avg buy 1,300.0 KRW per 1 USD, now ...`. The performance sheet's index card
  reads the note from `Rates and lists`. `Dashboard`, `Input` and `Rates and lists` change in
  the English and other-base digest files.
- #50 piece 1 (decided 2026-12-13), a new hidden sheet `지난 환율` / `Past rates`, after
  `통화 계산` / `Currency calc`: two columns, the day and the rate into the base, for each of
  the eleven foreign-currency slots of the currency sheet, the code over them on row 3
  ([calculation-rules.md](calculation-rules.md#exchange-rates-for-foreign-trades)). No formula
  reads it yet. Every digest file gains this sheet; no other sheet changes. No contract name
  changes.
- #50 piece 4 (decided 2026-12-13), a new hidden sheet `지난 시세` / `Past closes`, after
  `지난 환율` / `Past rates`: `A3` the first day of the history, column A the codes held in
  it, column B the day the closes of each of the first hundred start, then two columns, the
  day and the close, for each of those, the code and the divisor of a minor unit over them on
  row 3
  ([calculation-rules.md](calculation-rules.md#past-closes)). No formula reads it yet. Every
  digest file gains this sheet; no other sheet changes. No contract name changes.
- #50 piece 3 (decided 2026-12-13), a foreign row is valued at its own day's rate
  ([calculation-rules.md](calculation-rules.md#exchange-rates-for-foreign-trades)): `거래 계산`
  gains CU, the past rate of the row's currency on its day, which M, R, AF, AR, AS, V and BT
  read; AL's heading no longer names today's rate. T books a return of capital's
  exchange-rate difference as a sale's. V weighs the cash out, not the net, so interest
  charged (typed below zero) and a fee above the amount book no FX loss, as the reference
  always had it. `입력` M's grey
  note reads `850 USD 그날 환율로 환전` / `850 USD at the rate that day`, and `오늘 환율로` only
  when there is no past rate. `검증` drops what past rates decide: in the won example 26 items
  become 20, in the dollar one 20 become 18. `사용법` says the same in two rows. `거래 계산`,
  `입력`, `사용법` and `검증` change in the three digest files. No contract name changes.
- #50 piece 6 (decided 2026-12-13), a new hidden sheet `날짜별 자산` / `Daily assets`, after
  `지난 시세` / `Past closes`: one row a day, oldest first, with total assets, net deposits and
  the part valued by hand in B:D, the worth of the codes past the hundredth in E, then for each
  currency slot its rate (F:Q) and its cash (R:AC), and for each code with closes its worth at
  the close and at a typed price or at cost (AD:HU); `A3` counts the days
  ([calculation-rules.md](calculation-rules.md#total-assets-on-past-days)). No formula reads it
  yet. Every digest file gains this sheet; no other sheet's content changes. The day columns
  of `지난 환율` and `지난 시세` show as dates down to the last row. No contract name changes.
- #50, the last row of `날짜별 자산` (decided 2026-12-13): B:D value today as the past days, no
  longer from the cards; the rates (G:Q) take Google's live rate on that row and the codes
  with closes (AD:HU) its live quote
  ([calculation-rules.md](calculation-rules.md#total-assets-on-past-days)). Its subtitle says
  so, and `사용법` that a manual price needs its Price date to count there. `날짜별 자산` and
  `사용법` change in the stored digests. `app/contract.json` says what the history does with
  `owl_manual_price_dates`; no contract name or version changes.
- #50 piece 7-1 (decided 2026-12-13), `날짜별 자산` gains six columns right of the codes, HV:IA:
  money put in and taken out on the day, its return, the index the days chain into, the index's
  highest so far and the drawdown
  ([calculation-rules.md](calculation-rules.md#daily-returns)). `거래 계산` gains CV, the money
  from outside (W) in the row's own currency, which the first two value at the day's rate. No
  other formula reads them yet. `거래 계산` and `날짜별 자산` change in the stored digests. No
  contract name changes.
- #50 (decided 2026-12-13), a day whose total assets are below 0 at its start or at its end has
  a return of 0 in `날짜별 자산` (HX), and the index goes on
  ([calculation-rules.md](calculation-rules.md#daily-returns)). Only `날짜별 자산` changes in
  the stored digests. No contract name changes.
- #50 piece 7-2 (decided 2026-12-13), the calculated history takes the place of the typed asset
  record on `성과`: B48's formula fills B48:J1878, newest day first, under a new title (B45), a
  line that explains it (B46) and the headings, which move from row 46 to row 47. `기간 수익률`
  becomes `하루 수익률`, and J, the note over J:N, becomes `직접 매긴 비중` in J alone. The two
  charts (J9, J12), the dashboard's trend (L10, L11) and, on `환율과 목록`, the time-weighted
  return, the fall from the peak and the largest fall (B21, B23, B24) read `날짜별 자산`; their
  captions and the dashboard's drawdown line say so. `owl_asset_record` keeps its name and size
  and stands on `환율과 목록` AB5:AD504, where nothing reads it. `대시보드`, `성과` and
  `환율과 목록` change in the stored digests. `app/contract.json` describes four names anew; no
  contract name or version changes.
- #50 piece 7-3 (decided 2026-12-13), an eleventh kind of warning names the codes past the
  hundred with past closes that the history counts at cost on a day. It stands tenth, in `B36`
  of `환율과 목록`, so the kind for an unknown currency, the longest, stays last; the kinds run
  to B37, the benchmark's five cells move down one (B38:B42) and the dashboard's bottom list
  gains a row (`TRIMMED` 55). The line over the history table (`성과` B46) says what a total
  below 0 means, and a fall of less than 0.05% shows as the peak on `대시보드` and `성과`.
  `사용법` gives today's limits (1,000 styled rows, five years, 100 codes) and no longer speaks
  of automatic recording. `대시보드`, `성과`, `환율과 목록`, `사용법` and `앱 계약` (where the two
  benchmark names point) change in the stored digests. No contract name changes.
- #408 (decided 2026-12-14), with a trade and no change to show for the chosen index, `B42` of
  `환율과 목록` says why: `지난 종가 없음` / `no past close` when Google gives no close in the week
  from the first trade day, else `지금 시세 없음` / `no price now`. The dashboard's card (N6) puts
  `같은 기간 · ` / `Index · ` before it, as `Same period · ` would not fit, and the performance
  sheet's card (K5) shows it alone, without the index's name. The change stays empty, and a sheet
  with no trade shows what it did. `대시보드`, `성과` and `환율과 목록` change in the stored
  digests. No contract name changes.
- #426, `rate_way` in `money.py`: for a rate of 0 or less, the left currency, the right
  currency and the unit are shown as they are, as the value already was, under one condition
  (`N(rate)<=0`), so the formula alone no longer reads `1 KRW = 0.00 USD`. The cells that use
  it mask a zero rate first, so no figure on a sheet changes. `대시보드` and `통화·환전` change
  in the stored digests (in English and in other bases' builds too). No contract name changes.
- #493, the small values Home reads: `환율과 목록` gains `B43` (return rate), `B44` and `B45`
  (today's change and its rate), `AF5:AG12` (asset class shares, largest first, cash a row),
  `AI5:AI10` (a short line for each watch signal) and `AK5:AK8` (each part of the gain over the
  total gain), and `앱 계약` mirrors the six names `owl_return_rate`, `owl_class_shares`,
  `owl_today_change`, `owl_today_change_rate`, `owl_signal_short` and `owl_parts_share` after the
  existing ones, so no earlier mirror moves. Only these two sheets change in the stored digests
  (in English and in other bases' builds too); no formula, value or address that was there
  changes. The contract version stays 8: names are added.
- #494, a new hidden sheet `주별 자산` / `Weekly assets`, after `날짜별 자산` / `Daily assets`: one
  row a week of the daily assets, A:C from row 5, 262 rows: the week's last day (a Sunday, and
  the last row is today, whatever its day), total assets and net deposits on it, picked from the
  daily sheet by one mask. `앱 계약` mirrors it as `owl_weekly` after the existing names; the
  contract version stays 8. The new sheet is added to every stored build's sheet list and
  digests (in English and in other bases' builds too), and `앱 계약` changes in them; no other
  sheet's digest moves.
- #495, a new hidden sheet `주별 벤치마크` / `Weekly benchmark`, after `주별 자산`: on the same
  weeks, the chosen index's close, its return and the time-weighted return, both since the later
  of the first trade day and five years ago; `앱 계약` mirrors `owl_weekly_benchmark` (262 x 3)
  and `owl_benchmark_change_5y` after the existing names, version still 8.
  `owl_benchmark_change` and the dashboard card are as before, since the first trade day. It
  asks Google for the index's daily closes and price and its currency's daily rates and rate
  (the dollar-style pair with the base; none when the index is in the base). As with #494, only
  the new sheet and `앱 계약` change in the stored digests.
- #496, the statistics of the weekly series on `주별 벤치마크` J:M and a risk-free rate cell at
  `설정` J13 (label I13, merged down like the switch's; 3%, -100% to 100%). `앱 계약` mirrors
  `owl_stats_portfolio`, `owl_stats_benchmark`, `owl_stats_difference` and
  `owl_return_difference`; version still 8. The stored digests of `설정`, `주별 벤치마크` and
  `앱 계약` change, no other.
- #497, realised gain by year and month on `환율과 목록` AM4:AY7 (the year in AM, the months in
  AN:AY), mirrored on `앱 계약` as `owl_realized_by_month` after the existing names; version
  still 8. The stored digests of `환율과 목록` and `앱 계약` change, no other.
- #498, first part: the dashboard runs from column B to Y (B to O before), with its header row
  on rows 1 and 2, frozen (the logo's place left empty, then the indexes and the rate), the
  warning line on row 3 (B3, was B2) and today's date on row 4. P to Y take the draft's width;
  B to O keep theirs until every block is rebuilt, so that no label is cut. No name on
  `앱 계약` moves. The stored digests of `대시보드` change, no other.
- #498, second part: the "내 자산" number band on rows 4 to 8 (the total on amber; today's
  change, money in, gain, annualised return and the goal with its bar). Until their pieces,
  the index card and the trend line stand on rows 10 to 12, in the draft's chart places.
  `owl_total_gain` mirrors O6 (was H7); the drop-down for another currency is at U4 (was D8),
  the index at B12 (was N8). Version still 8. The stored digests of `대시보드`, `통화 계산`,
  `주별 벤치마크`, `환율과 목록` and `앱 계약` change, no other.
- #498, third part: the watch list on rows 20 to 26, a tag (B), a name (C:D) and a sentence
  (E to Y) each; the currency drop-down is at S20 (was M14). The blocks below move down six
  rows. `owl_signals` keeps its order (name, code, sentence): `환율과 목록` BA5:BC10 copies
  the three, and the contract sheet mirrors that block. Version still 8. The stored digests of
  `대시보드`, `통화 계산`, `환율과 목록` and `앱 계약` change, no other.
- #498, fourth part: the benchmark block on rows 28 to 40: the portfolio's return, the
  chosen index's and their difference, then the seven statistics of #496. Its subtitle names
  the period's first day (`HISTORY_START`). It takes the place of the "same period" card;
  the card's note on how the number is shown is on the footnote (row 40). The index's
  drop-down is at V28 (was B12). The blocks below move down fifteen rows. The stored digests
  of `대시보드`, `주별 벤치마크`, `환율과 목록` and `앱 계약` change, no other.
- #498, fifth part: "번 돈의 구성" (B to K) and dividends and interest (M to Y) on rows 43 to
  50. The four parts show largest first, each on one zero line, with its share of what was
  made. `owl_parts` keeps its order: it moves to `환율과 목록` BE5:BG8, which the dashboard
  sorts. The dividends block has the dividends sheet's twelve-month total (a year back from
  today), its twelfth, and a column for each of the last twelve calendar months, so the
  columns need not add up to the total. Each month is its own chart in its name's column,
  as the columns have two widths until the last piece; all have the largest month as their
  top, and zeros each side of the value, more in a wider column, for bars of one thickness. The monthly columns of money put in and realised
  gain are gone. The asset-class block, the map and the warnings move down (rows 52, 59, 67).
  Version still 8. The stored digests of `대시보드`, `환율과 목록` and `앱 계약` change, no
  other.
- #498, a fix before the last piece: the first trade day (`owl_first_day`, `환율과 목록` B22)
  is "" with no counted trade. It was 0, as `COUNT` of the empty value a failed `FILTER` left
  was 1, so a sheet without trades read as starting on a day. Version still 8. The stored
  digest of `환율과 목록` changes, no other.
- #498, sixth part: the largest holdings (B to K) and asset classes and currencies (M to Y)
  on rows 52 to 59, then today's map (B to K) and realised gain by month (M to Y) on rows 61
  to 65. Classes and currencies list largest first, five rows, the fifth the rest together
  when there are more; the columns left of each list are the doughnuts' places (#499). The
  monthly map's unit follows the base: 10,000 without decimals, `1.2K` from 1,000 with them,
  and one decimal under one shown unit, with no thousands separator and no decimal from
  10K so that five characters do. Its cells hold text, so the colours read the lists sheet's
  amounts. A class's share takes two columns (R to S). The list of today's movers and the
  tiles' weight line are gone. No name on `앱 계약` moves. The stored digests of `대시보드`
  change, no other. B to O keep their widths until the next part.
- #498, last part: the columns take the draft's widths (B to K about 64 px, L 32 px, M to Y
  42 px). The total is 36 pt and the band's other figures 14 pt, smaller than the draft, so
  large amounts fit; some labels are a size smaller. The trend line, until the charts (#499),
  runs B to Y, and a heading's name takes six narrow columns from M. The class doughnut's
  place, M and N, is now about 84 px wide.
- #499, first part: a column of axis labels beside the weeks, `주별 자산` D and `주별 벤치마크`
  E, for the two time charts the next part puts on the dashboard: the year and month on the
  first row and on the first row of each January and July, empty on the rest (a month's first
  row only, as the last row is today and can share a first week with a Sunday), because Google
  Sheets prints a label on every week of a date axis and on a text axis only the labels that
  are not empty.
  Nothing reads them yet. Also on `환율과 목록` AL5:AL9: the five shares of the dashboard's
  class list (R55 to R59) as numbers, `=N(...)`, 0 where the list has none, for the class
  doughnut: Google Sheets writes its text for a chart with no data over a range of nothing but
  `""`, and draws an empty box over numbers, as it does for the currency doughnut. The stored
  digests of `주별 자산`, `주별 벤치마크` and `환율과 목록` change, no other. No name on
  `앱 계약` moves.
- #499, second part: the four charts: the asset trend over B10 to Y18, the benchmark over B29
  to K39, the class doughnut over M55 to N59 and the currency doughnut over T55 to V59, each
  anchored from cell to cell so that it follows the columns (Google Sheets' are narrower than
  the widths set). The two time charts take their axis labels from the label columns of the
  first part; the class doughnut reads its names from the dashboard's class list (O, rows 55
  to 59) and its numbers from the first part's cells. Charts are not cells: no stored digest
  changes in this part. No name on `앱 계약` moves.
- #501 (decided 2026-12-15, the confirmed draft): the band's drop-down on `대시보드` `U4`
  (`VIEW_CURRENCY`) converts all five amounts of "내 자산", not only the total: the total,
  today's change, money put in, what was made and the goal, each its base figure divided by
  `VIEW_RATE`, with the decimals of the picked currency (`money.DECIMALS`). A converted
  amount is text (`FIXED`), as a number format cannot follow the pick; it is a number in the
  base's own format while nothing is picked, for the base, and when the pick has no rate, in
  which case the total's label says so after it. The labels name the pick: `총자산 (USD)`,
  `오늘 변동 (USD)`. Percentages, the annualised return and the goal's share do not change.
  The total's old `≈ 70,000 USD (오늘 환율)` addition is gone, and with it the two words
  `view_mid` and `view_end`. What was made is now worked out once on `환율과 목록` `B46`
  (`MADE`, in the base), and that is what `owl_total_gain` mirrors, so the card can show it
  in the pick's currency; the "번 돈의 구성" block reads it too. The stored digests of
  `대시보드`, `환율과 목록` and `앱 계약` change, no other. No name on `앱 계약` moves.
- #536 (decided 2026-12-16): a held code whose manual price cell holds a number, 0 too, is
  not a code with no quote. `owl_holding_no_quote` (`보유 계산` AY) is empty on it, the
  dashboard's "no price" count leaves it out, and the settings sheet's check cell no longer
  says `시세 없음: 수동 현재가 적기` / `No price: type a manual price` on it; a typed 0 values
  the code at 0. The guide's row on a price of 0 says to type 0 as the manual price of a
  delisted code. The stored digests of `보유 계산`, `설정`, `환율과 목록` (where the warning
  kinds live) and the guide's first 102 rows change, in both languages and every base, no
  other. No name on `앱 계약` moves and the version stays 8: the flag's text already said "no
  typed price". Only the column `H` line of `owl_holdings`' `columns` has more words.
- #541: the dashboard's caption under the annualized return (`대시보드` `S8`, which says
  `1년 미만: 연환산하지 않음` or `입출금 시점 반영`; English `<1 year: not annualized` or
  `Weighs deposit timing`) is named `owl_xirr_note`, a read, so the app shows the sheet's
  words under the figure. The cell itself does not change; the name is added last, so no
  earlier name moves and the version stays 8. Only the stored digest of `앱 계약` changes,
  in both languages and every base.
