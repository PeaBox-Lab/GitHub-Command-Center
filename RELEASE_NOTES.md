# GitHub Command Center 3.88.0 Release Notes

Theme consistency release.

## Fixes
- Cached shell views now repaint their container background with the active palette as soon as you switch themes.
- Legacy specialist windows opened from the unified shell now reuse the shell's ttk theme. They no longer reset shared button, tree and notebook styles back to the hardcoded light palette.
- Standalone legacy windows still keep their original light fallback, so existing `GCC_LEGACY_UI=1` behavior is unchanged.

## Compatibility
All v3.71-v3.87 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No account, network call, telemetry or new navigation view was added.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.88.0.
