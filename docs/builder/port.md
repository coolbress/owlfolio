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

## The one deliberate difference: the guide's Apps Script sections

The prototype's guide sheet ("사용법") ended with three sections that only
worked with its Apps Script: turning on automatic recording, opening the phone
app, and the script itself, pasted into the sheet one line per row (514 lines).
The port leaves these three sections out, by the maintainer's decision on #5:
copying an Apps Script into the sheet is leaving the product, because the app
creates the sheet and reads and writes it itself.

Everything above them is ported unchanged. Because the guide's whole-sheet
digest can no longer match, `tests/data/old_guide_prefix.json` holds the
prototype guide's digest of the rows above the first left-out section (row
70), made from the prototype's output, and the guide's test compares those
rows and checks nothing is written from row 70 on. The guide now ends at row
68 (`layout.GD_LAST_ROW`) instead of 607.

Text that still refers to automatic recording is kept as it was, since the
port changes no words: the guide's time-zone line ("자동 기록을 켜면 알아서
바뀝니다") and the dashboard's drawdown hint ("사용법 시트의 자동 기록"). They
are left for the change that redesigns recording. So is the guide's "입력
시트는 2,000줄까지 꾸며 두었고", which says 2,000 where the input sheet
styles 1,000 rows.
