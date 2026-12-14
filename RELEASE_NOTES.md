# GitHub Command Center 3.119.0 Release Notes

History async detail release.

## What was reviewed
The last deferred R4 item: History's `_detail()` ran `git show --stat --format=fuller` synchronously on the Tk thread for every selection change (the log list itself is a fast, debounced read and stays synchronous). On large commits that froze selection feedback.

## Changes
- **Async commit detail**: selecting a commit now shows "Loading commit details…" immediately and loads via the shell's background queued path (`run_git_text` → `git-text` event → callback). A per-view token guards against stale responses when the user clicks through commits quickly.
- Selection preservation across refresh (v3.111.0) works unchanged on top of the async path; failures surface in the detail pane with the git error text.
- No feature changed; no account, telemetry or provider call during render was added.

## Deliberately deferred
`cli.py` parser/report split, Forge view split, SBOM-from-wheel, Docker/xvfb hang localization, and owner-gated publication/signing per `REVAMP_PLAN.md` / `.sdlc/07-roadmap-and-final-status.md`.

## Compatibility
All v3.71-v3.118 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No provider call happens while a view renders.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.119.0.
