# Changelog

The format is [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and
versions follow [Semantic Versioning](https://semver.org/).

> This file stays, before the first release and after it: plinth's floor
> check fails a repository without it. *Keep a Changelog* collects
> entries per release; until the first tag, `[Unreleased]` is the only
> section. When releases start, add a section per version and a compare
> link for each: `[1.0.0]: https://github.com/<owner>/<repo>/compare/v0.9.0...v1.0.0`

## [Unreleased]

## [0.1.0] - 2026-12-17

The first release.

### Added
- The builder, `owlfolio build`, which makes the sheet template as an `.xlsx`
  that Google Sheets converts: trades go on one input sheet and the sheet works
  out holdings, currencies, dividends, rebalancing, performance and a dashboard,
  with prices and rates from Google Sheets.
- Four blank templates attached to the release: Korean and English, each with
  KRW or USD as the base currency.
- The phone app (PWA), deployed from `main` to GitHub Pages: it makes the sheet
  in the user's own Google Drive from a template, adds trades to it and shows
  what the sheet worked out. Its Google sign-in is in testing.

[Unreleased]: https://github.com/coolbress/owlfolio/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/coolbress/owlfolio/releases/tag/v0.1.0
