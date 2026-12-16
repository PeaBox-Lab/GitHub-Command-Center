# GitHub Command Center 3.120.0 Release Notes

CLI parser/report split release.

## What was reviewed
`cli.py` had grown to 902 lines mixing three concerns: the argparse definition, the shared report builders, and the entry point. The TUI and the app dispatcher import from it (`build_report`, `report_namespace`, `EDITOR_ADAPTERS`, `SYNC_OPERATIONS`, `CLI_COMMANDS`), so the split had to preserve that public surface exactly.

## Changes
- **`cli_parser.py`**: the parser definition (`build_parser`, `_add_common`, `_common_parser`, `_clip`) plus the command constants.
- **`cli_reports.py`**: every report builder, `REPORT_BUILDERS`, `build_report` and `report_namespace` (the shared surface for the TUI and future adapters).
- **`cli.py`**: keeps `main`, `_emit`, `_cmd_tui`, the handler table and re-exports the shared names, so `python -m github_command_center.cli`, the `gccc` console script, the TUI and the app dispatcher all work unchanged.
- CLI tests were updated to patch the module that now owns each collaborator (`discover_repositories`, `PluginCatalogService`, `_plugin_catalog`, `shutil.which`, `subprocess.run`) instead of the facade.
- No behavior changed; no account, telemetry or provider call during render was added.

## Deliberately deferred
Forge view split, SBOM-from-wheel, Docker/xvfb hang localization, and owner-gated publication/signing per `.sdlc/07-roadmap-and-final-status.md`.

## Compatibility
All v3.71-v3.119 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No provider call happens while a view renders.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.120.0.
