# GitHub Command Center 3.114.0 Release Notes

GUI verification fixes release.

## What was reviewed
Every screen was captured with a real repository selected at both the default window size and the 1080×680 minimum (diagnostic harness, seven views × two sizes, no exceptions). The captures showed: the header overflowing at minimum width (Theme clipped, Commands squeezed to a few letters, Profiles pushed off-screen) because the repository button fell back to the full path when discovery hadn't matched it; Home content taller than the window with no scroll; Tools' Launch/Toggle-favorite buttons below the expanding tree where the packer clips them first; Changes' file actions clipped at minimum height, then overflowing the narrow pane; Changes/History split panes starting starved at their minimum widths; the History rail glyph (◷) rendering as a missing-glyph box; and the font scale being applied after ttk styles were already configured.

## Changes
- **Header**: repository label is short (`name · branch · health`, folder-name fallback with normalized path matching), subtitle shortened, Commands button compact with a minimum width, uniform vertical padding, and pack order fixed so visual order matches tab order.
- **Home**: scrollable canvas (same pattern as Forge) — the portfolio is always reachable.
- **Tools**: Launch/Toggle-favorite moved above the tree; category list themed (accent selection, shorter height) and the tools table uses the shared scrollable tree with stretch-last-column layout.
- **Changes**: file actions above the tree in a wrapping FlowRow (Stage/Unstage/Discard/Clean preview all visible at minimum width); **History/Changes panes** start at a 55% sash via `set_initial_sash`; column widths trimmed to minimum-size-safe values; tree wrapper stretches only the last column so headings stay visible.
- **Icons/fonts**: History rail icon changed to a widely supported glyph; font scale is now applied before the theme manager configures ttk styles.
- Committed screenshots under `docs/screenshots/` refreshed. No feature changed; no account, telemetry or provider call during render was added.
- Docker status: the bounded xvfb rerun from 3.113.0 is still completing its install/test phases; the CI xvfb job remains the reliable Linux GUI gate.

## Deliberately deferred
Changes composer repositioning, Forge collapsible sections, History async loading, owner-gated publication/signing, and the remaining R6 splits per `REVAMP_PLAN.md`.

## Compatibility
All v3.71-v3.113 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No provider call happens while a view renders.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.114.0.
