# GitHub Command Center 3.96.0 Release Notes

Actions run detail release.

## What was reviewed
The installed `gh` CLI was reviewed locally with `--help` only; no API call, sign-in or browser action was made during the review. `gh run view --json` exposes `jobs`, `status`, `conclusion`, `headBranch`, `event` and `url`, so the run inspector consumes stable JSON rather than scraping terminal output. No log flag is used, so only lightweight run and job metadata is requested.

## Changes
- The Forge view now offers a capability-gated **Actions run detail** panel. Enter a run ID and press **Load details** (or Enter).
- GitHub uses `gh run view --json` with `databaseId,number,displayTitle,name,status,conclusion,event,headBranch,workflowName,url,jobs`.
- The first row is the workflow-run summary with conclusion, event and branch; following rows are jobs with their status and safe browser links.
- The panel reuses the generalized by-number widget shared with PR and issue detail: validation, background provider call, error/**Retry** and **Open selected** / double-click handling.
- The shared `ForgeProvider` contract and tests were extended with `run_detail`. No credential is read or stored by GCC, and no CLI call happens while a view renders.

## Deliberately deferred
Authentication, issuing writes/comments, closing or merging, repo administration, secrets/variables, rulesets, codespaces, projects, discussions, extensions, code/commits search and raw `gh api` access stay in the CLI or in later increments. Those flows need their own explicit dry-run, confirmation and credential-boundary design before they belong in the GUI.

## Compatibility
All v3.71-v3.95 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No account, telemetry or new navigation view was added.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.96.0.
