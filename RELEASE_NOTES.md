# GitHub Command Center 3.103.0 Release Notes

Actions caches release.

## What was reviewed
The installed `gh` CLI was reviewed locally with `--help` only; no API call, sign-in or browser action was made during the review. `gh cache list --help` documents `--json` with the fields `createdAt`, `id`, `key`, `lastAccessedAt`, `ref`, `sizeInBytes` and `version`, plus `--limit`, so the panel consumes stable JSON rather than scraping table output. The command returns no URL field, so cache rows intentionally have no browser link, and cache deletion is not offered.

## Changes
- The Forge view now offers a capability-gated **Actions caches** panel. Press **Load caches** to list the repository's Actions caches.
- GitHub uses `gh cache list --json id,key,ref,sizeInBytes,createdAt,lastAccessedAt --limit 25`.
- Rows show the cache ID, key (capped at 200 characters), ref (capped at 120) and a human-readable size such as `1.5 MB`.
- The panel uses the existing background provider boundary, shows an error with **Retry** on CLI failure and reads no token. It is read-only; clearing caches stays in the CLI.
- The shared `ForgeProvider` contract and tests were extended with `cache_list`. No credential is read or stored by GCC, and no CLI call happens while a view renders.
- No account, telemetry, navigation view or provider call during render was added.

## Deliberately deferred
Authentication, issuing writes/comments, closing or merging, repo administration, secrets/variables, rulesets, codespaces, projects, discussions, extensions, code/commits search and raw `gh api` access stay in the CLI or in later increments. Those flows need their own explicit dry-run, confirmation and credential-boundary design before they belong in the GUI.

## Compatibility
All v3.71-v3.102 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No provider call happens while a view renders.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.103.0.
