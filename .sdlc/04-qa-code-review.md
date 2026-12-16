# 04 — QA Code Review

**Verdict: APPROVED with documented ratchet baselines** (2026-12-14, guideline adoption A2/A3).

## Fixed during review
- 349 unused imports removed repo-wide (F401); the 13 remaining were
  false positives in lazy `__getattr__` loaders, refactored to
  `importlib` (`centers/developer/__init__.py`, `centers/git_productivity/__init__.py`).
- **Real bug:** `app.py` async failure handler captured `exc` in a lambda
  scheduled after the except block — Python deletes `exc`, so delivery
  would NameError. Bound as a default arg.
- **Real bug:** `plugin_catalog` fallback constructed `PluginManifest`
  without required `command` — would TypeError on invalid entries. Fixed.
- **Latent shadowing:** Bitbucket/Azure providers stored context in
  `self.repository`, shadowing the protocol `repository()` method.
  Renamed to `repository_name`.
- Style fixes in maintained services (`diff_service` lambda assignment,
  one-liner splits in health_snapshot/update_service/startup_profiler/
  release_policy/update_policy).

## Ratchet baselines (pyproject per-file-ignores)
Legacy one-liner style (E701/E702) and the injection namespace are
grandfathered **only** in: `features/**`, `centers/**`, `local_git_gui.py`
(+F401/F403/F821 — its imports are injected into domain modules), Gen-0
`app.py`, six legacy `ui/` helper files, legacy gate scripts, and
`tests/**` (E701/E702). Maintained surfaces (shell, views, services,
providers, cli/tui, mcp) are fully checked. Burn down per module during
the domains migration (R6 note).

⚠️ Lesson recorded: never run bare `ruff --fix` on `local_git_gui.py` —
its imports look unused locally but are injected into domain modules.

## mypy scope
`[tool.mypy]` checks `core/`, `models/`, `providers/`, `services/`, all of
`ui/`, `mcp/`, legacy Gen-0 `app.py`, `cli.py`/`cli_parser.py`/
`cli_reports.py` and `tui.py` (95 files, zero errors as of v3.124.0).
Remaining on the burn-down list: `centers/` and `features/domains/`
(`github_command_center.egg-info`-style untyped legacy code); add
directories to `files` as they reach zero. Protocol optional methods in
`providers/base.py` have default `[]` implementations so
capability-gated adapters are not abstract.

## Ratchet results (v3.124.0)
`app.py` slice: default-mode mypy was vacuously clean (untyped defs are
not body-checked); `--check-untyped-defs` showed 21 in-file errors (328
including imported legacy deps, mostly `features/domains/`). Fully
annotated `app.py` signatures so bodies are checked in both modes;
renamed `self.client` → `self.github_client` (shadowed a `tk.Misc`
method); `_load_all` raises handled `RuntimeError` when disconnected.
Live legacy-shell smoke caught a pre-existing `KeyError: 'nav_fg'` in
`switch()` — palettes define `nav_text`; fixed with `.get("nav_text", …)`.

## Ratchet results (v3.123.0)
MCP slice: 14 errors fixed — `ToolContext` services narrowed to
non-Optional `default_factory` fields (explicit-`None` tolerance and
custom injection preserved; prefs session roots/prompts path applied
only to still-default instances), `_json()` returns `dict`, stdio
`response: dict | None` annotation. Verified with a semantics script
(default prefs pickup, explicit `None`, custom instance preservation)
plus `test_mcp_tools`/`test_mcp_protocol`.

## Ratchet results (v3.122.0)
`ruff check github_command_center tests scripts` passes repo-wide (69
autofixable style errors plus the documented baselines above were the
last holdouts). Mypy burn-down fixed real defects: `agent_prompts`
focused a `StringVar` and shadowed `wm_command`; shell lambdas replaced
by `functools.partial`/typed helpers; `_views`/`_launch_windows` typed;
agent services narrowed; task-workspace plan narrowed.
