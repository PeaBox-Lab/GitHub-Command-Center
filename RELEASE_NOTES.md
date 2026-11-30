# GitHub Command Center 3.95.0 Release Notes

Issue detail release.

## What was reviewed
The installed `gh` CLI was reviewed locally with `--help` only; no API call, sign-in or browser action was made during the review. `gh issue view --json` exposes `comments`, `labels`, `body`, `createdAt`, `author` and `url`, so the issue inspector consumes stable JSON rather than scraping terminal output.

This release completes the detail-inspector story alongside the PR detail/checks panel added in v3.94.0.

## Changes
- The Forge view now offers a capability-gated **Issue detail** panel. Enter a numeric issue number and press **Load details** (or Enter).
- GitHub uses `gh issue view --json` with `number,title,state,author,url,body,labels,comments,createdAt`. The first row is the issue summary with its labels; following rows are comments with author, timestamp and a safe browser link.
- Comment bodies are collapsed to a single line and capped at 240 characters so one long comment cannot flood the table.
- The existing by-number widget was generalized so PR detail and issue detail share validation, the background provider boundary, error/**Retry** and **Open selected** / double-click handling.
- The shared `ForgeProvider` contract and tests were extended with `issue_detail`. No credential is read or stored by GCC, and no CLI call happens while a view renders.

## Deliberately deferred
Authentication, issuing writes/comments, closing or merging, repo administration, secrets/variables, rulesets, codespaces, projects, discussions, extensions, code/commits search and raw `gh api` access stay in the CLI or in later increments. Those flows need their own explicit dry-run, confirmation and credential-boundary design before they belong in the GUI.

## Compatibility
All v3.71-v3.94 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No account, telemetry or new navigation view was added.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.95.0.
