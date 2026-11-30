# GitHub Command Center 3.97.0 Release Notes

Release detail release.

## What was reviewed
The installed `gh` CLI was reviewed locally with `--help` only; no API call, sign-in or browser action was made during the review. `gh release view --json` exposes `tagName`, `name`, `body`, `isDraft`, `isPrerelease`, `publishedAt`, `url` and `assets`, so the release inspector consumes stable JSON rather than scraping terminal output.

## Changes
- The Forge view now offers a capability-gated **Release detail** panel. Enter a release tag and press **Load details** (or Enter).
- GitHub uses `gh release view --json` with `tagName,name,body,isDraft,isPrerelease,publishedAt,createdAt,url,assets`.
- The first row is the release summary, the second is its notes (collapsed to one line and capped at 480 characters), and the remaining rows are assets with content type and download count.
- The tag is validated as a single no-whitespace argv value with a 128-character cap and no leading hyphen, so it cannot be interpreted as a CLI flag.
- Asset rows deliberately carry no browser link, so **Open selected** on an asset never triggers a download.
- The shared by-number detail widget was generalized to handle text identifiers too, and the `ForgeProvider` contract and tests were extended with `release_detail`. No credential is read or stored by GCC, and no CLI call happens while a view renders.

## Deliberately deferred
Authentication, issuing writes/comments, closing or merging, repo administration, secrets/variables, rulesets, codespaces, projects, discussions, extensions, code/commits search and raw `gh api` access stay in the CLI or in later increments. Those flows need their own explicit dry-run, confirmation and credential-boundary design before they belong in the GUI.

## Compatibility
All v3.71-v3.96 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No account, telemetry or new navigation view was added.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.97.0.
