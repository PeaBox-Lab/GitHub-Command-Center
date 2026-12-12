# GitHub Command Center 3.111.0 Release Notes

Revamp Iteration 4 release.

## What was reviewed
The per-view surfaces from the UI audit: Home's 10-button portfolio row, Changes with a clean tree showing a blank table (and Commit/Discard styling), History losing selection on refresh, Branches with no empty state or current-branch emphasis, Sync's blank remotes pane, and Forge rows opening only via button/double-click. Writing behavior tests for these exposed a deeper bug: `GitService.text()` returned `CommandResult.output`, which substitutes "Completed successfully." for empty stdout — so a clean `git status` was parsed as a fake file row ("Staged · Copied").

## Changes
- **Home**: agent/fleet launchers moved into a collapsed "Workspace tools ▸" section (one click to expand); Refresh and Load forge status remain primary.
- **Changes**: clean-tree empty-state row ("Working tree is clean — nothing to stage", excluded from path selection) and a danger-styled `Danger.TButton` for Discard.
- **History**: the selected commit and its detail survive refresh and search reloads.
- **Branches**: current branch highlighted with the accent tag; explicit "(no branches)" row.
- **Sync**: when no remotes exist the pane now explains how to add one instead of showing a blank box.
- **Forge**: pressing Return on a selected row opens it, matching double-click and the Open selected button across queues, search and detail inspectors.
- **Bug fix**: `GitService.text()` now returns the real joined stdout/stderr (empty stays empty); `CommandResult.output` retains its display sentinel for message surfaces. Regression tests cover the clean-status case at both layers.
- No feature or safety rule changed; no account, telemetry or provider call during render was added.

## Deliberately deferred
Changes composer repositioning, Forge collapsible sections and input preservation on refresh, History async loading, accessibility preference wiring and token/spacing unification (R5), and platform/release hardening (R6) per `REVAMP_PLAN.md`.

## Compatibility
All v3.71-v3.110 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No provider call happens while a view renders.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.111.0.
