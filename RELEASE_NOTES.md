# GitHub Command Center 3.117.0 Release Notes

Changes composer release.

## What was reviewed
Screenshot verification at minimum size showed the Commit composer clipped below the window even after moving it to the bottom. A layout probe (requested vs allocated heights) found the real cause: the diff-preview `tk.Text` reported a requested height of ~544px by default, so the Panedwindow claimed the whole viewport and the composer (packed last) was allocated ~1px. The same default inflated the History detail pane.

## Changes
- **Composer at the bottom, pinned**: the Commit card is packed first with `side="bottom"` so the packer reserves its height before the expanding panes; review first, commit last.
- **Explicit text heights**: diff preview and history detail panes now declare `height=6` (requested ~136px instead of ~530px).
- **Resize-safe panes**: the Changes file tree minimum is 3 rows (expanding when space allows), file actions use short labels in the wrapping FlowRow, and the split sash is placed after packing at 55%.
- Verified by recapture at 1080×680: working-tree actions, file rows and the full composer (message box + Commit) are all visible; default-size layout is unchanged in structure.
- No feature changed; no account, telemetry or provider call during render was added. Docker/xvfb status is unchanged from 3.115.0/3.116.0 (CI xvfb job is the Linux GUI gate).

## Deliberately deferred
History async loading, `cli.py`/Forge code splits, SBOM-from-wheel, and owner-gated publication/signing per `REVAMP_PLAN.md`.

## Compatibility
All v3.71-v3.116 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No provider call happens while a view renders.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.117.0.
