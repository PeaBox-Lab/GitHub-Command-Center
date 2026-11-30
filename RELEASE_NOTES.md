# GitHub Command Center 3.83.0 Release Notes

Local-first surfaces and safe ecosystem release.

## New features
- `gccc` CLI and `gccc-tui` expose local Git reports, safe fleet plans, task worktrees, agent reports, plugin management, editor adapters, and the MCP audit log through one shared report layer. Git works offline; only an applied sync plan can contact a remote.
- The offline plugin catalog discovers bundled, user, and project manifests, assesses them with the existing allowlist/permission/trust model, and installs only after a reviewed dry run plus `--apply`.
- Offline publisher verification pins only non-secret SHA-256 key fingerprints and checks HMAC signatures plus local package digests. Failed verification blocks installation.
- Editor adapters generate VS Code/Cursor tasks and JetBrains run configurations for read-only or dry-run GCC reports. Existing editor settings are preserved by safe merge and writes happen only after review.

## Compatibility
All v3.71-v3.82 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.83.0.
