# GitHub Command Center 3.98.0 Release Notes

Repository portfolio release.

## What was reviewed
The installed `gh` CLI was reviewed locally with `--help` only; no API call, sign-in or browser action was made during the review. `gh repo list --json` exposes the fields used here (`nameWithOwner`, `name`, `description`, `visibility`, `isPrivate`, `primaryLanguage` and `url`) and supports `--limit` plus `--no-archived`, so the portfolio consumes stable JSON rather than scraping terminal output.

## Changes
- The Forge view now offers a capability-gated **My repositories** panel. Press **Load repositories** to list the signed-in user's non-archived repositories.
- GitHub uses `gh repo list --json` with `nameWithOwner,name,description,visibility,isPrivate,primaryLanguage,url`, `--limit 25` and `--no-archived`.
- Rows reuse the shared normalized shape: repository name, description, visibility and primary language, with a browser link taken only from the CLI result.
- The panel uses the existing background provider boundary, shows an error with **Retry** on CLI failure, and reads no token.
- The shared `ForgeProvider` contract and tests were extended with `repo_list`. Forge view tests now isolate background workspace discovery so an unrelated startup scan cannot rebuild an active panel mid-interaction.
- No account, telemetry, navigation view or provider call during render was added.

## Deliberately deferred
Authentication, issuing writes/comments, closing or merging, repo administration, secrets/variables, rulesets, codespaces, projects, discussions, extensions, code/commits search and raw `gh api` access stay in the CLI or in later increments. Those flows need their own explicit dry-run, confirmation and credential-boundary design before they belong in the GUI.

## Compatibility
All v3.71-v3.97 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No provider call happens while a view renders.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.98.0.
