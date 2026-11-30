# GitHub Command Center 3.86.0 Release Notes

Workspace profile safety release.

## Fixes and safeguards
- **Import no longer deletes saved profiles.** The Import dialog now offers Yes (replace all), No (merge, the safe default), and Cancel. Merge keeps unrelated local profiles and updates entries with matching names.
- The unified shell's **★ Profiles** menu refreshes as soon as the full Workspace Profiles manager closes, so edits made there are immediately visible.
- Active-profile matching now normalizes repository paths, so equivalent paths with different separators, dot segments or letter case still resolve to the right profile.
- New profiles store an absolute repository path, and the shell keeps profile storage beside the local preferences file.

## Compatibility
All v3.71-v3.85 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No account, network call, telemetry or new navigation view was added.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.86.0.
