# GitHub Command Center 3.115.0 Release Notes

Collapsible Forge queues release.

## What was reviewed
Screenshot verification at minimum width showed the Forge page's remaining usability problem: fourteen stacked queue panels (mostly empty placeholder tables) form a multi-thousand-pixel wall inside the scroll canvas. Changes/History column headings also clipped at 1080px. The bounded Docker/xvfb rerun was checked: dependencies install, but the GUI pytest phase again produced no output and was terminated after ~2 hours; the container was removed. The CI xvfb job added in R1 remains the trustworthy Linux GUI gate.

## Changes
- **Collapsible Forge queues**: every review queue (repository, repositories, my work, PRs, issues, actions, releases, workflows, caches) gained a ▾/▸ toggle in its header. Collapsing hides the controls and table; the choice per queue kind survives refresh. Sections re-expand in place without reordering siblings.
- **Minimum-width columns**: Changes state/file and History hash/date/author/subject widths trimmed so headings and values stay visible at 1080px (long values remain reachable via the horizontal scrollbars).
- Verification was by recapture: all seven views at default and minimum sizes render with no exceptions, and the collapse/expand behavior is covered by widget tests.
- No feature changed; no account, telemetry or provider call during render was added.

## Deliberately deferred
Forge input/row preservation across refresh, Changes composer repositioning, History async loading, `cli.py`/Forge code splits, and owner-gated publication/signing per `REVAMP_PLAN.md`.

## Compatibility
All v3.71-v3.114 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No provider call happens while a view renders.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.115.0.
