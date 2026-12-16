# GitHub Command Center 3.124.0 Release Notes

Mypy ratchet release (legacy Gen-0 shell).

## What was reviewed
`app.py` (372 lines, the Gen-0 GitHub-first shell retained behind `GCC_LEGACY_UI=1`, plus the `main()` dispatcher for the `mcp`/CLI subcommands) reported zero mypy errors by default only because its functions are untyped and mypy does not body-check untyped defs. Under `--check-untyped-defs` it had 21 in-file errors (328 including imported legacy dependencies, mostly `features/domains/`).

## Changes
- **Fully annotated `app.py`** — every method/nested-function signature is typed, so its bodies are checked in both default and `--check-untyped-defs` modes — and added to `[tool.mypy]` (**95 files, zero errors**).
- **`self.client` renamed to `self.github_client`.** The old attribute shadowed a `tk.Misc` method (`Callable[[str | None], str]`), which caused most of the 21 errors (method-assignment, truthy-function, missing-attribute cascades). No external code used `.client` on the legacy class.
- **Handled disconnected state:** `_load_all` raises `RuntimeError("Not connected")` (caught by the existing async error boundary) instead of dereferencing `None` inside a worker thread; `new_repository`/`new_issue` guard via a narrowed local client, matching `refresh()`.
- **Bug fixed:** legacy `switch()` read palette key `nav_fg`, which no palette defines (`KeyError` on any view switch while a theme manager is active — pre-existing, found by a live legacy-shell smoke). Now reads `nav_text` with the previous fallback colour. The modern shell is unaffected.
- Default-arg lambdas replaced by named nested functions where mypy could not infer them (nav buttons, async failure callback); `langs` dict annotated. Modern shell, CLI/MCP dispatch and all seven views unchanged; no account, telemetry or provider call added.

## Deliberately deferred
`centers/` and `features/domains/` mypy coverage (328 errors under `--check-untyped-defs`, dominated by `workspace_productivity.py` with 187), domains injection migration, Docker/xvfb hang localization (P5), and owner-gated publication/signing per `.sdlc/07-roadmap-and-final-status.md`.

## Compatibility
All v3.71-v3.123 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No provider call happens while a view renders.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.124.0.
