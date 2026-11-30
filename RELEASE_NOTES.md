# GitHub Command Center 3.85.0 Release Notes

Workspace switching release.

## New features
- The unified shell now has a **★ Profiles** menu in the top bar. It saves the current repository + branch, lists saved profiles with their repository and preferred branch, and switches context in one click.
- Opening a profile checks local repository and branch health first. Missing branches ask before opening the repository without switching; missing or non-Git repositories are refused with a clear message.
- The active profile name is shown beside the menu and follows repository changes automatically.

## Fixes
- The legacy Workspace Profiles **Open** action now opens the Local Git window correctly instead of referencing an unavailable class.

## Compatibility
All v3.71-v3.84 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.85.0.
