# GitHub Command Center 3.110.0 Release Notes

Revamp Iteration 3 release.

## What was reviewed
The UI audit found only 53 of 193 commands readily discoverable: the rest required opening "All classic commands" in a second palette with substring-only search, and launches from that palette bypassed recents/favourites and stacked duplicate windows that could go stale across repository switches. The legacy list in `features/domains/workspace_productivity.py` was harvested mechanically (label, factory name, tags) and deduplicated against the modern registry.

## Changes
- **One catalog**: 146 legacy commands were added to the modern registry as data-only "Classic" specs (launch-resolved factories in `local_git_gui`'s namespace). Factories already present in the modern catalog are skipped, giving one spec per factory and 199 discoverable commands in Ctrl+K and Tools. The legacy "All classic commands" palette remains reachable for parity during transition.
- **Singleton launches**: launching a tool that is already open lifts and focuses its window instead of opening a duplicate; recents/favourites now learn classic-command usage through the shared launch path.
- **Stale-window guard**: tracked tool windows close automatically when the selected repository changes, preventing actions against the previous repository.
- No command, centre or safety rule was removed or changed; no account, telemetry or provider call during render was added.

## Deliberately deferred
Retiring the legacy palette window (after daily-use parity), geometry clamping for legacy windows, the `local_git_gui` import side-effect removal, per-view layout polish (R4), tokens/accessibility wiring (R5), and platform/release hardening (R6) per `REVAMP_PLAN.md`.

## Compatibility
All v3.71-v3.109 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No provider call happens while a view renders.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.110.0.
