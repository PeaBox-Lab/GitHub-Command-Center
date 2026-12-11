# GitHub Command Center 3.100.0 Release Notes

Pull request reviews and job lifecycle release.

## What was reviewed
The installed `gh` CLI was reviewed locally with `--help` only; no API call, sign-in or browser action was made during the review. `gh pr view --help` lists `reviews` among its JSON fields, so review rows reuse the existing pull request detail call instead of a new command. The background job service was reviewed for status/handle ordering after the full suite exposed an intermittent failure.

## Changes
- **Pull request detail** now appends up to 20 review rows after its checks. Each row shows the reviewer, the review state (`approved`, `changes_requested`, `commented`, ...) and the comment collapsed to one line and capped at 240 characters.
- Reviews are read from the same `gh pr view --json` response, so no additional CLI call or network surface was added.
- Fixed a `JobService` lifecycle race: the worker cleared its `process` handle only after publishing a terminal status, so a caller that waited for `Failed`/`Completed` could still see a live `Popen`. The handle is now cleared first, then the terminal status is published.
- Added a repeated-run regression test that asserts a terminal job status always implies `process is None`.
- No account, telemetry, navigation view or provider call during render was added.

## Deliberately deferred
Authentication, issuing writes/comments, closing or merging, repo administration, secrets/variables, rulesets, codespaces, projects, discussions, extensions, code/commits search and raw `gh api` access stay in the CLI or in later increments. Those flows need their own explicit dry-run, confirmation and credential-boundary design before they belong in the GUI.

## Compatibility
All v3.71-v3.99 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No provider call happens while a view renders.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.100.0.
