# GitHub Command Center 3.116.0 Release Notes

Forge state preservation release.

## What was reviewed
The Forge view rebuilt every panel on refresh (which also fires on theme changes and git completions), destroying loaded rows and typed search/detail inputs — the audit's F8 finding. The fix was verified with a behavior test: load the repository queue, type a search query and a detail number, refresh, and assert rows/inputs survive with zero additional provider calls.

## Changes
- **Row snapshots**: successful queue/search/detail fills snapshot their rows and URLs per panel kind; rebuilds restore them without refetching. Failed loads clear the snapshot so an error/**Retry** state is never masked by stale rows.
- **Input preservation**: search query + scope and every detail-inspector identifier (PR/issue/run numbers, PR-files number, release tag) are captured before rebuild and restored into the new widgets.
- Collapsed-section state (v3.115.0), async loading, error/**Retry** and Open-selected behavior are unchanged. No feature was removed; no account, telemetry or provider call during render was added. Refresh additionally never calls the provider for restored panels.

## Deliberately deferred
Changes composer repositioning, History async loading, `cli.py`/Forge code splits, and owner-gated publication/signing per `REVAMP_PLAN.md`.

## Compatibility
All v3.71-v3.115 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No provider call happens while a view renders.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.116.0.
