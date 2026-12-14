# Releasing owlfolio

Researched 2026-12-14. Repository state read at `main` `dc42047`.

## Question

How does owlfolio go from one person's tool to something others use: when is
the first tag made, what must be true before a few known people use it, and
what must be true before anyone can? Each answer needs the sign-in, the app's
delivery, the version numbers and the store question settled in the right
order.

## Decided (2026-12-14)

The project opens in three stages
([#203](https://github.com/coolbress/owlfolio/issues/203), Decisions).

| Stage | Who | What it waits for |
| --- | --- | --- |
| 1. First tag | Nobody new | Immutable releases turned on, then `v0.1.0`, made after the owner's real sheet has been made again by the app (2026-12-16 or after). |
| 2. A few known people | People on the sign-in's test list | The list in [#149](https://github.com/coolbress/owlfolio/issues/149); a Settings line showing which build runs; the address settled (below). |
| 3. Anyone | Any Google account | The sign-in set to "In production"; brand verification if the consent screen is to show the app's name. |

The app keeps no version of its own. It is deployed on every merge, and the
contract number says whether app and sheet match (#203).

## The three stages and what holds each

### Stage 1: the first tag

State in the repository on 2026-12-14 (read from the repository, not from
GitHub's settings page):

- No GitHub Release and no git tag exist. `release.yml` has only run on pull
  requests, never on a tag.
- `release.yml` runs on a tag `v*`. It checks that the tag equals the version
  in `pyproject.toml` (now `0.1.0`) and that the tagged commit is on `main`. It
  builds the four workbooks, drafts a release, uploads them and publishes. It
  stops if the tag already has a release.
- The steps are in
  [`docs/how-to/publish-a-release.md`](../how-to/publish-a-release.md): the
  owner pushes the tag, and a tag ruleset refuses moving or deleting `v*` tags.
- Nothing is published to a package index
  (decided in [#3](https://github.com/coolbress/owlfolio/issues/3), 2026-12-06).
- #203 still has two unticked items: immutable releases turned on (they were
  off on 2026-12-07), and the first tag itself. It also advises a review of
  `release.yml`'s publishing job before the first tag, because that job was
  merged without a review and publishing cannot be undone.

What immutability does, from
[GitHub's page](https://docs.github.com/en/code-security/supply-chain-security/understanding-your-software-supply-chain/immutable-releases):

- "Immutable releases are releases where the assets and associated Git tag
  cannot be changed after publication." A release attestation (tag, commit SHA
  and assets) is generated automatically.
- "Only the assets and tag are locked." Deleting a release leaves its tag name
  unusable.
- The setting's steps are on another page, "Preventing changes to your
  releases", which was not read.

### Stage 2: a few known people

- A single install by a friend already counts as "someone other than the
  owner" (#149, decided 2026-12-06): the installed app's address, storage and
  permissions are tied to its origin, so they cannot move to another domain
  with the data.
- So whether the address stays on `github.io` is settled before stage 2, not
  at stage 3 (#149, 2026-12-14). Today the app is served from the project's
  `github.io` address and the consent list shows that address, not "owlfolio"
  (#149). The decision of 2026-12-06 was a free Pages address and no domain
  for now, with the address kept in one place (#3).
- Until the sign-in is "In production", every person must be on the test list
  (next section).
- The privacy policy and notice are not in the repository yet: none in
  `app/src`, `app/index.html`, `docs` or the README. The only notice is the
  one in `app/src/words.ts` that GOOGLEFINANCE values are delayed up to 20
  minutes and are information, not advice. A policy link is #149's.

### Stage 3: anyone

- The sign-in "In production", and brand verification if the app's name and
  logo are to show (next section).
- Legal review before any store listing or money is involved (#3, #149).

## Signing in with Google

The app signs in with the browser token model: a "Web application" client, a
whole-page redirect, the implicit flow, and the scope `drive.file` only (#162,
#3). A code exchange without a client secret was tried and refused with
400 "client_secret is missing", so a refresh token would need a server
(#157, experiment 1, 2026-12-10).

### Testing and In production

From [Google's page on publishing status](https://support.google.com/cloud/answer/15549945):

- "Projects configured with a publishing status of Testing are limited to up
  to 100 test users."
- "Projects configured with a publishing status of In production are available
  to any user with a Google Account."
- "Authorizations by a test user will expire seven days from the time of
  consent." Scopes limited to email, profile and openid are exempt. Refresh
  tokens for offline access also expire in seven days in Testing.
- The 100-user cap counts users who grant permission over the project's whole
  lifetime and cannot be reset.

What the project saw (#162, 2026-12-07): with the app in Testing, an account not
on the test list gets a 403 `access_denied` ("Access blocked"); a test user
sees an "unverified app" warning, then the consent screen. No later record of
a change of status exists.

Does the seven-day limit reach this app?

- Google's
  [token-model guide](https://developers.google.com/identity/oauth2/web/guides/use-token-model)
  says "there is no need to store per-user refresh tokens on your backend
  server", that access tokens "have a short lifetime", and that renewal goes
  through `requestAccessToken()` "from a user-driven event such as a button
  press". It says nothing about Testing.
- **Inference, not a stated fact:** with no refresh token, the refresh-token
  expiry is not the visible problem. The 100-user cap and "test users only"
  still apply.
- Whether the test user's seven-day grant forces a fresh consent in the token
  model is **unconfirmed**. #157's third experiment measures it: a throwaway
  Cloud project, External, `drive.file`, no test users. Its token was made
  2026-12-08 19:12 KST and is checked after 2026-12-16 19:12. The decision of
  2026-12-14 is not to restart it, and then to leave the page unopened more
  than eight days, pressing on or after 2026-12-25 (#157).

### drive.file is a non-sensitive scope

- The Drive guide lists `drive.file` under
  ["Non-sensitive scopes"](https://developers.google.com/workspace/drive/api/guides/api-specific-auth)
  and `drive` under "Restricted scopes".
- The [Sheets scopes page](https://developers.google.com/workspace/sheets/api/scopes)
  marks `spreadsheets` "Sensitive" and `drive.file` "Recommended
  Non-sensitive", and says to "choose the most narrowly focused scope
  possible".
- [`spreadsheets.create`](https://developers.google.com/workspace/sheets/api/reference/rest/v4/spreadsheets/create)
  accepts `drive`, `drive.file` or `spreadsheets`, so an app with
  `drive.file` only can create sheets. The scope lists for `values.get`,
  `values.update` and `batchUpdate` were **not fetched**; they are probably the
  same.
- A `drive.file` app touches only files it created or the user opened with
  it (a reading, not a quoted line). Never asking for `spreadsheets` keeps
  the app non-sensitive.

### Verification and brand verification

- ["If your app utilizes only non-sensitive scopes, it is not mandatory for
  your app to complete the app verification process."](https://support.google.com/cloud/answer/13463073)
  An app that wants its name and logo on the consent screen needs a lighter
  "brand verification". Restricted scopes need annual re-verification.
- The page
  ["When is verification not needed"](https://support.google.com/cloud/answer/13464323)
  lists personal mode, a limited audience under 100 users, development and
  test, service-owned data, internal Workspace use and admin-trusted apps. In
  the part read it did not list "non-sensitive scopes only" as an exemption,
  which sits oddly with the sentence above. **The sources are split across
  pages**; the first was followed in the decision of 2026-12-14.
- Brand verification
  ([Google](https://developers.google.com/identity/protocols/oauth2/production-readiness/brand-verification)):
  - "Your home page must be publicly accessible, and not just accessible to
    your site's logged-in users."
  - Domain ownership is checked in Google Search Console, on the "top private
    domain".
  - The privacy policy must be "hosted within the same domain as your
    application's home page".
  - Automated review "typically takes a few minutes"; manual review "usually
    takes 2-3 business days".
- Sensitive-scope verification
  ([Google](https://developers.google.com/identity/protocols/oauth2/production-readiness/sensitive-scope-verification))
  "can take up to 10 days to complete" and needs a demo video, the same
  domain rules and a privacy policy. It would apply only if `spreadsheets`
  were added.
- Google's
  [production-readiness overview](https://developers.google.com/identity/protocols/oauth2/production-readiness/overview)
  calls "Published, Unverified" "Strongly discouraged" and "Published,
  Verified" "Required for public apps that request sensitive and restricted
  scopes".
- **Is a `github.io` address accepted? Unconfirmed.** No official statement
  was found. Two forum reports describe trouble with shared hosting domains:
  [GitHub Pages, "Domain not found"](https://discuss.google.dev/t/google-oauth-domain-not-found-for-verified-github-pages-domain/404025)
  (no answer seen) and
  [a `vercel.app` address](https://discuss.google.dev/t/oauth-branding-verification-stuck-home-page-url-not-registered-despite-search-console-verification-vercel-app/396107).
  Reading, **an inference**: ownership is checked on the top private domain,
  and `github.io` is shared, so an owned custom domain is probably needed for
  brand verification.
- **Does a non-sensitive-only app in production show the "unverified app"
  screen? Unconfirmed.** Google describes that warning for sensitive or
  restricted scopes before verification
  ([page](https://support.google.com/cloud/answer/15549945)). In #157's third
  experiment (2026-12-08), an account not on any list saw an ordinary consent
  screen with no warning and no "verification required"; Publish was disabled
  until a home page URL and a privacy policy URL were entered. That project
  was External with `drive.file` and no test users, but was not in
  production, so it does not settle the question.

### Policy

- "You must publish a privacy policy that fully documents how your application
  interacts with user data"
  ([API Services User Data Policy](https://developers.google.com/terms/api-services-user-data-policy)).
  The disclosure covers who you are, what data and why; a later new data type
  means updating the policy and asking consent again.
- Its Limited Use text names the "Sensitive" and "Restricted" scopes;
  `drive.file` is not named. So Limited Use is formally for those scopes,
  while the privacy-policy and honest-disclosure rules apply to every app
  (also
  [Google](https://support.google.com/cloud/answer/13464323)). Its bullets are
  worth following anyway: no transfer except to provide user-facing features,
  no human reads without consent, no ads, no credit-worthiness use.
- The consent screen shows "the app's name, home page, terms of service, and
  privacy policy"
  ([Google](https://developers.google.com/identity/protocols/oauth2/production-readiness/policy-compliance)),
  and the home page must describe the functionality and link the policy.
- A "not financial advice" disclaimer and terms: no authoritative source was
  read. **Unconfirmed**; the project's own decision is to accept quote terms
  with a notice and to review legally before store or money (#3).

## Delivering the app and updating it

How it is delivered now (from the repository):

- GitHub Pages serves the app; every push to `main` rebuilds the app and the
  four templates and redeploys them (`pages-deploy.yml`, environment
  `github-pages`). Pages keeps no old versions.
- The app is a PWA (`vite-plugin-pwa`, `registerType` "prompt"). A new version
  is offered, and the waiting service worker is told to take over only when the
  person accepts (`app/src/update.ts`, #160).

What the platform says:

- [Service worker lifecycle](https://web.dev/articles/service-worker-lifecycle):
  "Your service worker is considered updated if it's byte-different to the one
  the browser already has." A new worker waits until the old one controls no
  clients. "`skipWaiting()` means that your new service worker is likely
  controlling pages that were loaded with an older version."
  "If this might break things, don't use `skipWaiting()`."
- [Workbox's update pattern](https://developer.chrome.com/docs/workbox/handling-service-worker-updates):
  listen for `waiting`, ask the user, post `{type: 'SKIP_WAITING'}`, reload on
  `controlling`; "you may want to auto-save or persist transient state before
  triggering the reload."
- [Custom Pages workflows](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages):
  `deploy-pages` needs `pages: write` and `id-token: write`; the default
  environment is `github-pages`, and "An environment must be established to
  enforce branch/deployment protection rules."
- [Deployment protection](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/control-deployments):
  required reviewers make a job wait for approval; it fails after 30 days.
- [Pages limits](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits):
  1 GB site, 100 GB a month soft bandwidth, 10 builds an hour (not for custom
  Actions workflows); Pages "shouldn't be used for sensitive transactions like
  sending passwords or credit card numbers".

Not found: how to preview before deploying on Pages, how to roll back, and
whether small apps are better served by continuous deploy or tagged releases.
No page read covers them (**unconfirmed**). Two common approaches are named
without a source: a second repository or fork with its own Pages site, or a
separate branch and environment with reviewers for previews; and, for a
rollback, reverting the commit on `main` or re-running the deploy workflow on
an earlier commit.

## Version numbers and change notes

State: `pyproject.toml` has `0.1.0`; `CHANGELOG.md` has only "Unreleased:
Initial skeleton"; `app/package.json` is private and has no version. The
contract version (`app/contract.json`, now 8) is not the release version:
`scripts/build_templates.py` refuses to build if a template's contract differs
from the app's, and the release notes name both.

What the standards say:

- [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/): "Changelogs
  are for humans, not machines."; the types are Added, Changed, Deprecated,
  Removed, Fixed, Security; "Mention whether you follow Semantic Versioning."
- [Semantic Versioning](https://semver.org/): "Software using Semantic
  Versioning MUST declare a public API." "Major version zero (0.y.z) is for
  initial development." The contract between app and template is a natural
  candidate for that public API (a reading; no source says so).
- [release-please](https://github.com/googleapis/release-please):
  "automates CHANGELOG generation, the creation of GitHub releases, and version
  bumps"; "It does not handle publication to package managers"; it "assumes you
  are using Conventional Commit messages" (fix is a patch, feat a minor, `!` a
  major); several artifacts in one repository are supported through a manifest.
  How a part is named in the tag is not on the page read (**unconfirmed**; the
  manifest page was not fetched).

Not found: a source for CalVer against SemVer, or for one version against
per-part tags. Since the decision of 2026-12-14 leaves the app without a
version of its own, one tag line remains in use; that is an inference from the
decision, not a source.

## The Python tool and the workbooks

The tool is installed from the repository with `git clone` and `uv sync`; the
README has nothing yet for end users, and its line 5 ("the phone app is still
being built") no longer matches the deployed app. It is rewritten in the pull
request that sets the version for the first tag (#203, decided 2026-12-14).

Options read:

- [Artifact attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations):
  "create unfalsifiable provenance and integrity guarantees", meeting "SLSA
  v1.0 Build Level 2"; consumers check with `gh attestation verify`. Public
  repositories use the Sigstore public-good instance. The cost for public
  repositories is not on the page (**unconfirmed**). The repository has no
  attestations today.
- [PyPI Trusted Publishing](https://docs.pypi.org/trusted-publishers/): short
  lived tokens through OIDC, so "users no longer need to manually create API
  tokens"; GitHub Actions is a supported provider. The project has decided not
  to publish to PyPI (#3, #198); this is recorded in case that changes.
- [uv tools](https://docs.astral.sh/uv/guides/tools/) shows
  `uvx --from git+https://github.com/httpie/cli httpie`, and says a specific
  tag can be used the same way (`@tag`). Installing from a release wheel URL
  is not shown there (**unconfirmed**).
- Whether a tool for a few users should be on PyPI: no source gives a rule. A
  reading, not sourced: a tag plus a release wheel with attestation avoids a
  PyPI name and account to keep up.

## Google Play

- [Trusted Web Activity](https://developer.chrome.com/docs/android/trusted-web-activity/overview)
  opens a PWA "using a protocol based on Custom Tabs"; Bubblewrap is "a NodeJs
  library / CLI to generate and build Trusted Web Activity projects"; it needs
  Digital Asset Links, which tie the app and the site to the same developer.
- [Fee](https://support.google.com/googleplay/android-developer/answer/6112435):
  "There is a US$25 one-time registration fee."
- [Closed testing](https://support.google.com/googleplay/android-developer/answer/14151465):
  personal accounts created after 2023-11-13 need "a minimum of 12 testers who
  have been opted in continuously for at least 14 days" before production
  access.
- Whether a wrapper is worth it for a tool of this size is a judgment, not
  sourced. The project's own decision: no store listing in the first version;
  Android is promised and iPhone is not checked (#3). The wrapper is still open
  in #149.

## Examples found

Found, not checked in depth; none combines the browser token model,
`drive.file` and the Sheets API:

- [kelly9968/budgit](https://github.com/kelly9968/budgit): a budgeting PWA
  syncing to a Google Sheet through Apps Script.
- [nagacoder/moneyflux](https://github.com/nagacoder/moneyflux): a Next.js PWA
  with Sheets as its backend, through Apps Script.
- [jakubgarfield/expenses](https://github.com/jakubgarfield/expenses): a React
  PWA on Google Sheets, MIT licence, listed as inactive.
- [A blog post](https://dev.to/dpkpr/i-built-a-personal-finance-app-that-doesnt-touch-your-data-2fl4)
  on an app using Sheets and `drive.file`; no public repository seen.

Their release and versioning practice was not checked.

## Not verified

Google's pages were read on 2026-12-14 through a tool that summarises pages,
so quotes are close to the words, not byte-exact, and the pages show no dates.

- Whether `github.io` is accepted for brand verification.
- Whether a non-sensitive-only app in production still shows the "unverified
  app" screen.
- Whether the seven-day test-user expiry forces a fresh consent in the token
  model (#157, experiment 3, pending; experiment 2 is unticked).
- The conflict between the two verification pages above.
- The scopes listed for `values.get`, `values.update` and `batchUpdate`.
- Preview, rollback, and continuous deploy against tagged releases on Pages.
- Per-part tag names in release-please; CalVer against SemVer.
- The cost of attestations on public repositories; installing from a release
  wheel URL with `uv`.
- The "not financial advice" wording and terms.
- Release practice of the example projects.
- The repository's settings and Google Cloud console were not read: that
  immutable releases are off rests on #203 of 2026-12-07, and the app's
  "Testing" status on #162 of 2026-12-07.
- Real phones: an older Samsung, a non-Samsung Android and an iPhone have not
  been looked at (#149).
