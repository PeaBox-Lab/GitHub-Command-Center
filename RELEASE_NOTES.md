# GitHub Command Center 3.99.0 Release Notes

Pull request files release.

## What was reviewed
The installed `gh` CLI was reviewed locally with `--help` only; no API call, sign-in or browser action was made during the review. `gh pr diff --name-only` exposes a simple list of changed file paths, so the file list consumes stable output rather than scraping patch text. The `--color never` flag ensures plain output without ANSI codes.

## Changes
- The Forge view now offers a capability-gated **Pull request files** panel. Enter a PR number and press **Load files** to list changed files.
- GitHub uses `gh pr diff --name-only --color never` to return up to 200 file paths, one per line.
- Rows reuse the shared normalized detail shape: file sequence number, file path, with no browser link (file paths alone are not safe URLs).
- The panel uses the existing background provider boundary, shows an error with **Retry** on CLI failure, and reads no token.
- The shared `ForgeProvider` contract and tests were extended with `pr_files`. No credential is read or stored by GCC, and no CLI call happens while a view renders.
- No account, telemetry, navigation view or provider call during render was added.

## Deliberately deferred
Authentication, issuing writes/comments, closing or merging, repo administration, secrets/variables, rulesets, codespaces, projects, discussions, extensions, code/commits search and raw `gh api` access stay in the CLI or in later increments. Those flows need their own explicit dry-run, confirmation and credential-boundary design before they belong in the GUI.

## Compatibility
All v3.71-v3.98 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No provider call happens while a view renders.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.99.0.