# GitHub Command Center 3.93.0 Release Notes

Forge search release.

## What was reviewed
The installed `gh` CLI (2.104.0) was reviewed locally with `--help` only; no API call, sign-in or browser action was made during the review. `gh search issues`, `gh search prs` and `gh search repos` all support `--json` and `--limit`, so results can be consumed without scraping terminal output.

GCC continues to add GUI actions incrementally rather than mirroring every administrative or mutating command. This release takes the next high-value read-only slice: searching across issues, pull requests and repositories.

## Changes
- The Forge view now offers an on-demand **Search** panel for providers with the `search` capability. GitHub uses `gh search issues --json`, `gh search prs --json` and `gh search repos --json` through the existing provider contract.
- A fixed scope selector limits each request to Issues, Pull requests or Repositories. The query is passed as one argv value after `--`, never through a shell, and is capped at 200 characters.
- Results are normalized to the shared row shape: type, number, title, state, repository and author. Repository results map full name to title and visibility to state.
- The panel reuses the background loader, error/**Retry** handling and **Open selected** / double-click action. No query is sent while a view renders.

## Deliberately deferred
Authentication, issuing writes/comments, closing or merging, repo administration, secrets/variables, rulesets, codespaces, projects, discussions, extensions, code/commits search and raw `gh api` access stay in the CLI or in later increments. Those flows need their own explicit dry-run, confirmation and credential-boundary design before they belong in the GUI.

## Compatibility
All v3.71-v3.92 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No account, telemetry or new navigation view was added.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.93.0.
