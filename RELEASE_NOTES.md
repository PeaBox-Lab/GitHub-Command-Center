# GitHub Command Center 3.108.0 Release Notes

Revamp Iteration 1 release.

## What was reviewed
Three parallel audits (architecture, UI/UX, QA) of the whole codebase at v3.107.0, captured in `REVAMP_PLAN.md`. Headline findings: duplicated rail+tab navigation, white-on-bright-accent contrast failures (Midnight 1.81:1, High-contrast 1.25:1), light-theme health colors on dark badges, a scrollbar-helper signature mismatch crashing six legacy centres, release scripts running unittest while CI runs pytest, GUI tests silently skipping headless, and an undeclared `keyring` dependency. Screenshots of all seven views were captured with the new `scripts/capture_ui_screenshots.py` harness and reviewed; they exposed a truncated rail hint and overflowing Forge capability chips.

## Changes
- **Single navigation**: the rail is the only navigator; the content area is a plain frame showing the selected view with consistent padding. The seven views, Ctrl+1-7 shortcuts and lazy building are unchanged.
- **Contrast**: every theme gained an `accent_fg` token used for accent buttons and selected tree/tab rows; the command palette's fixed grey was replaced with the theme muted token; health badges use dark-theme colors on dark themes.
- **Bug fix**: `ensure_horizontal_scrollbar(tree, parent=None)` now accepts the container six legacy centres pass, so those centres launch instead of raising `TypeError`.
- **QA alignment**: `build_release.py`, `reliability_report.py`, `windows_validate.py`, `CONTRIBUTING.md` and `USER_GUIDE.md` now run pytest; `keyring>=25.0` is a declared core dependency (matching `requirements.txt`); CI gained an `xvfb-run` GUI job on Linux.
- **Screenshots**: `docs/screenshots/{home,changes,history,branches,sync,forge,tools}.png`, regenerated with the capture script (DPI-aware, stubbed discovery, temp preferences).
- Roadmap: `REVAMP_PLAN.md` sequences R2-R6 (scrollbars/overflow, one 193-command catalog, per-view polish, tokens/accessibility, platform/release hardening). No feature was removed; no account, telemetry or provider call during render was added.

## Deliberately deferred
Tree/text scrollbar wrapper refactor, registry parity for legacy commands, singleton launch management, per-view layout polish, accessibility preference wiring, macOS packaging/notarization, signed installers, hosted package submissions, forge writes, and team/enterprise surfaces.

## Compatibility
All v3.71-v3.107 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No provider call happens while a view renders.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.108.0.
