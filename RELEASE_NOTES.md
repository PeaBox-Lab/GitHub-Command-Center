# GitHub Command Center 3.109.0 Release Notes

Revamp Iteration 2 release.

## What was reviewed
The UI audit's overflow findings were re-checked against the views: `base.tree()` attached no scrollbars in any modern view, the Changes/History/Sync text panes had none either, and Home's 10-button portfolio row and 6-button quick-actions row clipped at narrow widths. Remaining hard-coded "Segoe UI"/Consolas literals were found in the Changes, History, Sync and Tools views.

## Changes
- **Scrollable tables**: `base.tree()` now returns a delegating wrapper frame whose inner Treeview carries vertical and horizontal scrollbars. Existing callers (insert, item, bind, pack, custom `_gccc_*` attributes, tag_configure) keep working unchanged because the wrapper delegates the Treeview API.
- **Scrollable text**: new `scrollable_text()` helper; the Changes diff preview, History commit detail and Sync remotes panes gained vertical/horizontal scrollbars while remaining plain `tk.Text` widgets for existing code.
- **Wrapping button rows**: new `FlowRow` container reflows buttons onto new lines when the window narrows; Home quick actions and portfolio controls (including the agent/fleet launchers) now wrap instead of clipping. The portfolio summary label moved to its own line.
- **Font tokens completed** for the modern views: Changes, History, Sync and Tools now use `ui_font`/`FONT_MONO` like the shell, Home, Forge and palette.
- No feature, command, view or safety rule changed; no account, telemetry or provider call during render was added.

## Deliberately deferred
Home outer scroll canvas, wrapping rows in Branches/Sync, read-only preview panes, the one-catalog registry parity (R3), per-view layout polish (R4), spacing/accessibility wiring (R5), and platform/release hardening (R6) per `REVAMP_PLAN.md`.

## Compatibility
All v3.71-v3.108 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No provider call happens while a view renders.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.109.0.
