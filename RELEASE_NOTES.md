# GitHub Command Center 3.107.0 Release Notes

Modern shell release.

## What was reviewed
A full code and UI review of the unified shell (`ui/shell.py`), the seven views, `ui/styles.py` theming and the command palette found four concrete issues: hard-coded "Segoe UI" font literals (wrong metrics on macOS/Linux), per-theme accent colors that disagreed with the header accent, an overloaded header, and a Forge view that stacked about a dozen panels in a non-scrolling frame so lower panels could clip at small window heights. No feature gaps were found in the reviewed surfaces; the legacy specialist centers remain available unchanged through Tools and the palette.

## Changes
- **Platform font tokens**: `ui_font(size, semibold=...)` in `ui/styles.py` resolves Segoe UI (Windows), Helvetica Neue (macOS) and DejaVu Sans (Linux), with a bold weight where a semibold family is unavailable. Applied across the shell chrome, Home, Forge, shared view helpers and the command palette.
- **Coherent accents**: each theme's `accent` now equals its `header_accent`; Light and Dark moved to the indigo scale (`#4f46e5`/`#6366f1`) so selection, tabs and branding agree. Notebook tab padding reduced.
- **Cleaner header**: "⌘ Commands Ctrl+K" became "Commands Ctrl+K" and "? Help" became "Help".
- **Scrollable Forge view**: the panels now live in a canvas with a vertical scrollbar and mousewheel support (bound only while the pointer is over the view), so every panel is reachable at any window size. Refresh returns to the top and repaints with the active theme.
- All 193 palette commands, specialist centers, CLI/TUI/MCP surfaces, themes, profiles and safety rules are unchanged. No account, telemetry, navigation view or provider call during render was added.

## Deliberately deferred
Replacing the dual rail+tab navigation (kept because both paths are tested and keyboard-friendly), restyling the legacy specialist centers, macOS packaging/notarization, signed installers, hosted package submissions, forge writes, and team/enterprise policy surfaces.

## Compatibility
All v3.71-v3.106 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No provider call happens while a view renders.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.107.0.
