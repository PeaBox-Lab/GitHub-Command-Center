# GitHub Command Center 3.121.0 Release Notes

Forge view split and SBOM release.

## What was reviewed
Two remaining P6 roadmap items: the Forge view was still a single 934-line class mixing view lifecycle, scrolling, snapshots, alerts, provider panels, search, detail inspectors and review queues; and the release SBOM was generated from `requirements.txt` rather than the actual wheel that ships.

## Changes
- **Forge view split behind the unchanged `build()` facade**:
  - `forge.py` (225 lines): lifecycle, canvas scrolling, snapshot/input preservation, `_configure`, `_show_errors` and the browser boundary (`_open_homepage`, `_open_selected_url` — tests still patch `views.forge.webbrowser`).
  - `forge_alerts.py`: the aggregated alerts panel.
  - `forge_queues.py`: provider panels, search, detail inspectors and review queues.
  - `ForgeView` composes the mixins; every widget attribute used by tests (`_review_widgets`, `_forge_canvas`, `_collapsed_queues`, `_gccc_toggle`, …) is unchanged.
- **SBOM from the wheel**: the release workflow now runs `cyclonedx_py environment` after installing the built wheel (`pip install --force-reinstall dist/*.whl`), so the CycloneDX document reflects the shipped package and its real dependency metadata; the command was validated locally (CycloneDX, 82 components).
- No feature changed; no account, telemetry or provider call during render was added.

## Deliberately deferred
Docker/xvfb hang localization (P5), domains injection migration + UI mypy burn-down, and owner-gated publication/signing per `.sdlc/07-roadmap-and-final-status.md`.

## Compatibility
All v3.71-v3.120 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No provider call happens while a view renders.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.121.0.
