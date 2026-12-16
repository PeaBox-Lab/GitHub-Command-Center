# GitHub Command Center 3.123.0 Release Notes

Mypy ratchet release (MCP surface).

## What was reviewed
The v3.122.0 mypy scope covered 90 files; `mcp/` still had 14 errors in 2 files: `protocol.py:332` (`dict | None` assigned to a `dict` variable in the stdio loop) and 13 in `tools.py` (indexed assignment on the `object` returned by `_json()`, plus `None`-union service fields on `ToolContext` that `__post_init__` defaulted but mypy could not narrow across methods).

## Changes
- **Mypy scope widened** in `[tool.mypy]` to `github_command_center/mcp` — **94 files, zero errors**, enforced in CI.
- **`ToolContext` services are now non-Optional** with `default_factory` defaults (`fleet`, `task_workspaces`, `agent_configs`, `agent_attribution`, `agent_sessions`, `prompts`). `__post_init__` preserves the previous contract exactly:
  - explicit `None` for any service still falls back to a freshly constructed default;
  - custom-injected services (including test fakes assigned after construction) are kept untouched;
  - preferences-derived `agent_log_roots` are applied to session scan only when the injected service has no roots yet, and the preferences-adjacent prompt-library path is applied only when the prompt service still has its default path.
- **`_json()` is typed `-> dict`** (every call site passes an `asdict`/report payload) and the stdio loop annotates `response: dict | None`.
- Verified with a semantics script (default prefs pickup for sessions/prompts, explicit-`None` tolerance, custom-instance preservation) and the MCP test suites. No tool, token, audit or protocol behavior changed; no account, telemetry or provider call was added.

## Deliberately deferred
Legacy Gen-0 `app.py`, `centers/` and `features/domains/` mypy coverage (next slices), domains injection migration, Docker/xvfb hang localization (P5), and owner-gated publication/signing per `.sdlc/07-roadmap-and-final-status.md`.

## Compatibility
All v3.71-v3.122 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No provider call happens while a view renders.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.123.0.
