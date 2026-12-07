# Publish a release

A release is a page on GitHub with the four blank templates attached:
`owlfolio-ko-KRW.xlsx`, `owlfolio-ko-USD.xlsx`, `owlfolio-en-KRW.xlsx` and
`owlfolio-en-USD.xlsx`. It is for someone who uses the sheet without the app, or
who needs the workbook an older app was written for: GitHub Pages serves only the
current `main`. Nothing is published to a package index.

How it works: you push a version tag, such as `v0.1.0`. The workflow
`.github/workflows/release.yml` checks the tag, has `release-build.yml` build the
four workbooks, makes a draft release, uploads them to it, then publishes it. No password or token is
stored: the workflow uses the one GitHub gives each run.

## Once, before the first tag

Turn immutable releases on: **Settings** > **General** > **Releases** > **Enable
release immutability**. A published release's files and its tag can then not be
changed, and no file can be added later. `gh release verify v0.1.0` checks them.
This is a repository setting, so you change it, not the agent.

## Publish

1. Set the version. It is written in `pyproject.toml` (`version = "0.1.0"` to
   start). For a new release, ask the agent to raise it in a pull request, for
   example "raise the version to 0.2.0 with `uv version 0.2.0`", and add what
   changed to `CHANGELOG.md`. Merge it when its checks are green.
2. Push the tag, the version with a `v` in front, on the merged `main`:

   ```bash
   git fetch origin
   git tag v0.2.0 origin/main
   git push origin v0.2.0
   ```

   You push the tag yourself, not the agent: a release cannot be replaced, so
   letting it out is a person's decision.
3. Open the repository's **Actions** tab and the run named **Release**. When it
   is green, the page is under **Releases**, with the four workbooks and notes
   that name the workbooks' contract version, the one the app reads, and GitHub's
   list of changes. The contract version is the number of the names the app and
   the sheet agree on; it is not the release's version.

## When a release fails

Nothing is visible to others until the last step publishes the draft. The run
says which step stopped.

- **"The tag and the version differ."** The tag says one version,
  `pyproject.toml` another. The wrong tag stays: the repository's tag ruleset
  refuses to move or delete a `v*` tag, so its version number is used up. If the
  file's version has no tag yet, tag `origin/main` with it. Otherwise raise the
  version in a pull request to one with no tag, merge it, and tag that.
- **"The tag is not on main."** The tag points at a commit that never went
  through a pull request. It stays, as above: tag `origin/main` with a version
  that has no tag yet.
- **A step failed while drafting, uploading or publishing** (a network error,
  say). Open **Releases**: if a draft for the tag is there, delete the draft only,
  not the tag. Then press **Re-run jobs** > **Re-run failed jobs** on the run (or
  `gh run rerun <run id> --failed`).
- **"This tag already has a release."** The run found a draft or a published
  release under the tag and changed nothing: a draft may hold other notes or
  files, and publishing cannot be undone. A draft, one you wrote by hand too:
  delete it as above and re-run. A published release is final.

A wrong release that is already published is fixed only by a new version.

## Trying it without releasing

A pull request that changes `release.yml`, `release-build.yml` or
`scripts/build_templates.py` runs `release-build.yml` (`release / build`): it
makes the workbooks and the notes and prints them in the log. No tag is checked
and nothing is released. `release.yml`, which calls that build and then
publishes, runs on a tag only, so its tag checks and publishing step are first
tried by a tag.
