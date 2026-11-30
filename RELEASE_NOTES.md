# GitHub Command Center 3.92.0 Release Notes

Forge my-work inbox release.

## What was reviewed
The installed `gh` CLI (2.104.0) was reviewed locally with `--help` only; no API call, sign-in or browser action was made during the review. `gh issue status` and `gh pr status` support `--json`, so they can be consumed without scraping human-oriented text. Plain `gh status` does not support JSON and was deliberately not used.

GCC continues to add GUI actions incrementally rather than mirroring every administrative or mutating command. This release takes the next high-value read-only slice: the personal work inbox.

## Changes
- The Forge view now offers an on-demand **My work** panel for providers with the `my_work` capability. GitHub reads `gh issue status --json` and `gh pr status --json` through the existing provider contract.
- The adapter flattens both status objects into one normalized queue with type, bucket, number, title, state and author columns.
- The queue reuses the background loader, error/**Retry** handling and **Open selected** / double-click action from the pull-request and issue queues.
- No forge call happens while a view renders, and no token is read or stored by GCC. Failures or an unauthenticated CLI show a clear error instead of an empty result.

## Deliberately deferred
Authentication, issuing writes/comments, closing or merging, repo administration, secrets/variables, rulesets, codespaces, projects, discussions, extensions, search and raw `gh api` access stay in the CLI or in later increments. Those flows need their own explicit dry-run, confirmation and credential-boundary design before they belong in the GUI.

## Compatibility
All v3.71-v3.91 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No account, telemetry or new navigation view was added.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.92.0.
