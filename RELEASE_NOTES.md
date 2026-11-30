# GitHub Command Center 3.94.0 Release Notes

Read-only daily-use Forge batch release.

## What was reviewed
The installed `gh` CLI was reviewed locally with `--help` only; no API call, sign-in or browser action was made during the review. JSON field lists were confirmed for `gh repo view`, `gh run list`, `gh release list`, `gh pr view` and `gh pr checks`, so the new panels consume stable JSON rather than scraping terminal output.

GCC continues to add GUI actions incrementally rather than mirroring every administrative or mutating command. This release batches the remaining safe, frequently used read-only surfaces into one increment.

## Changes
- The Forge view now offers four additional capability-gated panels:
  - **Load repository** uses `gh repo view --json` for the current repository's name, description, visibility and default branch.
  - **Load actions** uses `gh run list --json` for recent workflow runs.
  - **Load releases** uses `gh release list --json` for published releases. Because that command does not return URLs, release rows have no browser link.
  - **Pull request detail** takes a numeric PR number and combines `gh pr view --json` with `gh pr checks --json`: the first row is the PR summary, followed by its check rows.
- All panels are user-initiated and run through the existing background provider boundary; rendering a view makes no CLI call.
- Rows are normalized to the shared shape, and every panel shows an error with **Retry** on CLI or authentication failure rather than an empty result.
- The shared `ForgeProvider` contract and conformance tests were extended to cover `repository`, `actions`, `releases` and `pr_detail`. No credential is read or stored by GCC.

## Deliberately deferred
Authentication, issuing writes/comments, closing or merging, repo administration, secrets/variables, rulesets, codespaces, projects, discussions, extensions, code/commits search and raw `gh api` access stay in the CLI or in later increments. Those flows need their own explicit dry-run, confirmation and credential-boundary design before they belong in the GUI.

## Compatibility
All v3.71-v3.93 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No account, telemetry or new navigation view was added.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.94.0.
