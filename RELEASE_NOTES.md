# GitHub Command Center 3.87.0 Release Notes

Plugin install safety release.

## Fixes and safeguards
- `gccc plugins install` now accepts the same `--key`, `--package` and `--keys-file` flags as `plugins verify`. When the local trust policy requires signatures, install can now verify the publisher HMAC and local package digest in the same offline invocation; key material is still never stored by GCC.
- Installing over an existing `.git/gccc-plugins` manifest is now blocked in the dry-run plan until you explicitly pass `--replace`. This makes overwrites a reviewed decision instead of an implicit outcome of `--apply`.
- No plugin is downloaded, executed, signed or implicitly trusted, and no account, network call or telemetry was added.

## Compatibility
All v3.71-v3.86 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.87.0.
