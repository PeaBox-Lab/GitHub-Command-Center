# GitHub Command Center 3.101.0 Release Notes

Forge view state preservation release.

## What was reviewed
The unified shell event loop was reviewed: background workspace discovery posted a `discover` event whose completion handler unconditionally rebuilt the active view. That rebuild destroyed loaded Forge panels, detail rows and typed queries whenever an unrelated scan finished. No new CLI command or network surface was involved.

## Changes
- Background discovery now refreshes the active view only when that view opts in. `BaseView` gains `refreshes_on_discovery = False`, and Home is the only view that enables it because it renders the workspace portfolio.
- Loaded Forge panels, typed search queries, detail rows and pending input survive a workspace scan.
- Added a Forge view regression test: load a repository panel, deliver a discovery completion event and assert the panel and its rows still exist. The test fails without the fix.
- No account, telemetry, navigation view or provider call during render was added.

## Deliberately deferred
Authentication, issuing writes/comments, closing or merging, repo administration, secrets/variables, rulesets, codespaces, projects, discussions, extensions, code/commits search and raw `gh api` access stay in the CLI or in later increments. Those flows need their own explicit dry-run, confirmation and credential-boundary design before they belong in the GUI.

## Compatibility
All v3.71-v3.100 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No provider call happens while a view renders.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.101.0.
