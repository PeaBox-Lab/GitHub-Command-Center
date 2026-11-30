# GitHub Command Center 3.90.0 Release Notes

Shared workspace open-safety release.

## Fix
- The **★ Profiles** quick menu and the full Workspace Profiles manager now use one read-only open plan from `WorkspaceHealthService`.
- The manager no longer opens a missing folder or non-Git directory, and no longer attempts a branch switch in a non-repository.
- When a saved branch is missing, both surfaces ask before opening the repository without switching. Declining leaves the current repository unchanged.
- Branch switching still happens only for profiles whose branch exists locally. No remote operation, fetch, pull or push was added.

## Compatibility
All v3.71-v3.89 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. Profiles remain local-only, with no account, network call, telemetry or new navigation view.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.90.0.
