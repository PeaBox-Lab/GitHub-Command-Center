# GitHub Command Center 3.105.0 Release Notes

Launch foundation release.

## What was reviewed
The release and packaging paths were reviewed end to end: CI matrices, the Inno Setup installer, `pyproject.toml` console scripts, the release-security workflow and the gate scripts. The gaps were platform coverage (no macOS job), install-by-name (no package-manager manifests) and first-impression surfaces (README pitch, community files).

## Changes
- **macOS CI** (`macos-latest`, Python 3.11/3.12/3.13): compile checks, `gccc`/`gccc-tui` entry points and the non-GUI test subset, so macOS regressions surface before packaging work expands.
- **Package manifest generator** (`scripts/generate_package_manifests.py`): renders winget, Scoop and Homebrew manifests offline from the single-source version and an optional release checksum. Without a checksum the fields carry an explicit placeholder, so a template can never pass as a verified manifest. `packaging/README.md` documents the release-to-registry checklist.
- **README landing page**: positioning ("Local-first. Forge-agnostic. Agent-aware."), an honest comparison table, a "What it does not do" section, `pipx install github-command-center` guidance and macOS Tk notes.
- **Community files**: Contributor Covenant `CODE_OF_CONDUCT.md`, bug/feature issue templates and a pull request checklist (tests, gates, no render-time provider calls, dry-run-first mutations).
- No account, telemetry, navigation view or provider call during render was added, and no manifest was submitted to any registry in this release.

## Deliberately deferred
macOS `.dmg`/`.pkg` packaging and notarization, Flatpak/AppImage, code signing, the actual winget/Scoop/Homebrew submissions (they need the signed release assets and registry accounts), forge writes, and team/enterprise policy surfaces.

## Compatibility
All v3.71-v3.104 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No provider call happens while a view renders.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.105.0.
