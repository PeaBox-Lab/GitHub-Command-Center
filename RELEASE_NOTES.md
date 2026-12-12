# GitHub Command Center 3.104.0 Release Notes

Pull request conversation release.

## What was reviewed
The installed `gh` CLI was reviewed locally with `--help` only; no API call, sign-in or browser action was made during the review. `gh pr view --help` lists `comments` among its JSON fields, so conversation comment rows reuse the existing pull request detail call instead of a new command.

## Changes
- **Pull request detail** now appends up to 20 conversation comment rows after its reviews. Each row shows the commenter, the timestamp and the body collapsed to one line and capped at 240 characters.
- Comments come from the same `gh pr view --json` response as the summary and reviews, so no additional CLI call or network surface was added.
- Comment rows keep the URL returned by the CLI, so **Open selected** can open the exact comment in the browser.
- No account, telemetry, navigation view or provider call during render was added.

## Deliberately deferred
Authentication, issuing writes/comments, closing or merging, repo administration, secrets/variables, rulesets, codespaces, projects, discussions, extensions, code/commits search and raw `gh api` access stay in the CLI or in later increments. Those flows need their own explicit dry-run, confirmation and credential-boundary design before they belong in the GUI.

## Compatibility
All v3.71-v3.103 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No provider call happens while a view renders.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.104.0.
