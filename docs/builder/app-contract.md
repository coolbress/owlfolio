# The app's contract: names and a version

The phone app finds what it reads and writes by name, never by a sheet's name,
its language or a cell address (#37). The names are defined in
`owlfolio.sheet.sheets.contract` and printed, with what each holds and whether
the app reads or writes it, by:

```bash
uv run owlfolio layout --json
```

- A value or block the app reads is mirrored on the hidden contract sheet
  (`앱 계약` / `App contract`) by a plain reference to its own sheet, and the
  name points at the mirror. A range the app writes is named where it is.
- The names start with `owl_`, are English, and are the same in every build.
- `owl_contract_version` holds the contract's version; `owl_language` holds
  the build's language, `ko` or `en`; `owl_base_currency` holds the base
  currency every total, cost and profit is in, `KRW`, `USD`, `JPY` or `EUR`,
  written when the template is built and never changed (#38). Until the rest
  of #38 lands, the command builds only `KRW`. The calculations read the base,
  but the dollar items, the number formats, the headings and the currency
  guess for a code still assume the won, so a build in another base, possible
  from Python alone, is not yet consistent with this name.
- Each verdict the app reads (`owl_verdict_*`) holds a code, 1 warn, 2 note,
  3 good, or nothing when there is nothing to judge: the app reads it with
  `UNFORMATTED_VALUE`, and turns a trade type
  word into its code with its own table of every language's words.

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
