# GitHub Command Center 3.89.0 Release Notes

Workspace profile storage consistency release.

## Fix
- The **★ Profiles** quick menu and the full Workspace Profiles manager now share one local profile service when the manager is opened from the unified shell. Saves, imports, edits and deletes made in either surface are immediately visible in the other.
- Standalone legacy windows still use their original default profile file. No automatic migration, copy or overwrite was added, so existing data is never moved without user action.

## Compatibility
All v3.71-v3.88 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No account, network call, telemetry or new navigation view was added.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.89.0.
