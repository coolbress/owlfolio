# owlfolio

> Free, open-source portfolio tracker that lives in your own Google Sheet. Log trades on a phone app (PWA) or in the sheet; the sheet does the math and prices. No server, your data stays in your Google account.

What exists today is the tool that builds the sheet template and the phone app, served from GitHub Pages at <https://coolbress.github.io/owlfolio/>. The app's Google sign-in is still in testing: only accounts on its test list can sign in.

## Getting started

```bash
git clone <this repository>
cd owlfolio
uv sync --locked   # 1. dependencies, the same command CI runs; the lockfile is used as is
uv run pytest      # 2. tests
```

## Building the spreadsheet

```bash
uv run owlfolio build --lang ko --base KRW --out portfolio.xlsx            # the blank template
uv run owlfolio build --lang ko --base KRW --out example.xlsx --sample     # with example trades and a check sheet
uv run owlfolio build --lang ko --base KRW --out shuffled.xlsx --sample --shuffle 7  # the same trades, rows shuffled
uv run owlfolio build --lang ko --base KRW --out edge.xlsx --edge-sample   # a second example of rare cases
```

`--lang` is `ko` (Korean) or `en` (English), and has no default: a template in
a language nobody chose would be a silent mistake. `--base` is the currency
every total, cost and profit is in, `KRW`, `USD`, `JPY` or `EUR`, and has no
default either: it cannot be changed later. Each base is supported or not
(decided 2026-12-05):

| Base | Status | Example build |
| --- | --- | --- |
| `KRW` | Supported | `--sample`, `--edge-sample` |
| `USD` | Supported | `--sample` |
| `EUR` | Builds; not supported | none |
| `JPY` | Builds; not supported | none: Google gives Tokyo stocks (`TYO:`) no quote |

Supported: a break is a bug, and its example build's check sheet is compared in
Google Sheets. Not supported: the template builds and its formulas are tested,
but there is no example build to check, and it may change. Google Sheets gives
no quote for `TYO:`, `SHA:` and `SGX:` (measured 2026-12-05); type their price
by hand in Settings ②.

The dollar example (`--base USD --sample`) holds US and Korean stocks and yen
cash, with one buy of a Korean stock paid partly from dollars; its check sheet
leaves out the four values Google's past rates move (the dollars held, that stock's
cost in dollars, and the totals of dividends and interest and of tax). The English template is still partly Korean while its words
are being translated (#36).

Import the file into Google Sheets (File > Import > Upload). With `--sample`,
the last visible sheet ("검증") compares the sheet's formulas with an
independent Python model of the same rules and should say every item matches.
With `--shuffle`, it should say the same: the sheet calculates in date order,
whatever order the rows are in. `--edge-sample` is for checking the template, not
for learning it: its trades are cases such as a sale of a code never bought, each
named in its row's memo, and its check sheet should also say every item matches.
How the template calculates is in
[`docs/builder/calculation-rules.md`](docs/builder/calculation-rules.md); how
it was ported from the earlier prototype, and what it leaves out, in
[`docs/builder/port.md`](docs/builder/port.md).

## Developing

```bash
uv run ruff check . && uv run ruff format .   # lint and format
uv run mypy .                                  # types
uv run pytest                                  # tests
uv build                                       # build
```

CI runs each of these as a separate check, plus a secret scan and CodeQL.
Pass them locally first. The list of required checks is the repository's
ruleset, so it is not repeated here.

## Releasing

A version tag (`v0.1.0`) makes a GitHub Release with the four blank templates
(Korean and English, each KRW and USD), through
[`.github/workflows/release.yml`](.github/workflows/release.yml). Nothing is
published to a package index. The templates of the current `main` are also
served beside the app on GitHub Pages, which keeps no older versions. The
steps, in plain words, are in
[`docs/how-to/publish-a-release.md`](docs/how-to/publish-a-release.md).

## Working with Claude Code

`.claude/settings.json` turns on the `Beginner or non-engineer` output style
for everyone who opens this repository in Claude Code. The agent does the same
engineering work and explains it for a beginner engineer or a non-engineer:
every change ends with what changed, why, and what to look at next; a merge,
a template update or a failure gets a report of what shows it and what is
still unknown; every decision comes with one recommended option. The text is
in [`.claude/output-styles/`](.claude/output-styles/).

To turn it off for yourself, type `/output-style default` in Claude Code. It
writes this to `.claude/settings.local.json`, which is yours alone and never
committed; writing it by hand does the same from the next session:

```json
{
  "outputStyle": "default"
}
```

Delete that line to have the style again.

A choice in your own `~/.claude/settings.json` does not turn it off: the
project's setting takes precedence over it.

`skillListingBudgetFraction` gives the list of skills the agent can pick from
1.5% of the model's context instead of 1%. On a model with 200k tokens of
context, 1% shortened some skill descriptions to about their name, so the
agent could not tell when to use them; at 1.5% none were shortened, and the
list grew by about 200 tokens in every session. On a 1M model nothing
changed.

## Contributing

[`CONTRIBUTING.md`](CONTRIBUTING.md), in particular the test policy. `main` is
protected; a change lands as a pull request with green checks.

## About this repository

Created from [`coolbress/plinth-template`](https://github.com/coolbress/plinth-template).
The CI checks come from [`coolbress/plinth`](https://github.com/coolbress/plinth).

## First day

- If the merge stays blocked on CodeQL, push once more: `git commit --allow-empty -m 'ci: trigger code scanning' && git push`.
- If your everyday gh token is fine-grained with selected repositories, add `owlfolio` to it: https://github.com/settings/personal-access-tokens
- Dependabot opens pull requests from the first minute: merge one when every required check is green, or close it. CodeQL does not analyse a head Dependabot pushed; `ci / deps` and the tests run on it, and `main` is analysed after the merge. Its first one usually lands while the door waits for CodeQL, so the door's own pull request is #2. After "Update branch" the merge stays blocked for a minute or two while the required checks and CodeQL run on the new head, and a merge tried then is refused with "the base branch policy prohibits the merge": wait for the state to read clean rather than adding an approval, which a person's own branch update did not need.

Made with [plinth](https://github.com/coolbress/plinth).
