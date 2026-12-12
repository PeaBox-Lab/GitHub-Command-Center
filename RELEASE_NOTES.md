# GitHub Command Center 3.102.0 Release Notes

Workflow definitions release.

## What was reviewed
The installed `gh` CLI was reviewed locally with `--help` only; no API call, sign-in or browser action was made during the review. `gh workflow list --help` documents `--json` with the fields `id`, `name`, `path` and `state`, plus `--limit`, so the panel consumes stable JSON rather than scraping table output. The command returns no URL field, so workflow rows intentionally have no browser link.

## Changes
- The Forge view now offers a capability-gated **Workflow definitions** panel. Press **Load workflows** to list the repository's workflows.
- GitHub uses `gh workflow list --json id,name,path,state --limit 25`.
- Rows show the workflow ID, name, state (`active`, `disabled_manually`, ...) and file path, reusing the shared normalized review-row shape.
- The panel uses the existing background provider boundary, shows an error with **Retry** on CLI failure and reads no token.
- The shared `ForgeProvider` contract and tests were extended with `workflow_list`. No credential is read or stored by GCC, and no CLI call happens while a view renders.
- No account, telemetry, navigation view or provider call during render was added.

## Deliberately deferred
Authentication, issuing writes/comments, closing or merging, repo administration, secrets/variables, rulesets, codespaces, projects, discussions, extensions, code/commits search and raw `gh api` access stay in the CLI or in later increments. Those flows need their own explicit dry-run, confirmation and credential-boundary design before they belong in the GUI.

## Compatibility
All v3.71-v3.101 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No provider call happens while a view renders.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.102.0.
