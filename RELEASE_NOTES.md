# GitHub Command Center 3.106.0 Release Notes

PyPI readiness release.

## What was reviewed
`pyproject.toml` was reviewed against the current PyPI/setuptools metadata guidance. The first build with a table-style license emitted deprecation warnings on current setuptools, so the project now uses the SPDX expression form instead.

## Changes
- **Complete PyPI metadata**: `license = "MIT"` (SPDX), build requirement `setuptools>=77`, author "PeaBox Lab", keywords (`git`, `github`, `gui`, `developer-tools`, `tui`, `mcp`, `git-workflow`, `recovery`), Trove classifiers for Windows/Linux/macOS and Python 3.10-3.13, and project URLs (Homepage, Repository, Issues, Changelog, Documentation).
- **Verified from the built artifact**: a wheel built in an isolated environment contains the expected `METADATA` (`License-Expression: MIT`, all five `Project-URL` entries, OS/Python classifiers), and all four console entry points (`github-command-center`, `gccc`, `gccc-tui`, `gccc-mcp`) resolve to callables.
- **Publishing path documented**: `packaging/README.md` now records PyPI Trusted Publishing (pending publisher for this repo/workflow with environment `pypi`; never commit API tokens).
- No package was uploaded, and no account, telemetry, navigation view or provider call during render was added.

## Deliberately deferred
The actual PyPI upload (needs the owner account and trusted-publisher configuration), macOS `.dmg`/`.pkg` packaging and notarization, Flatpak/AppImage, code signing, winget/Scoop/Homebrew submissions, forge writes, and team/enterprise policy surfaces.

## Compatibility
All v3.71-v3.105 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No provider call happens while a view renders.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.106.0.
