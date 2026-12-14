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
`[tool.mypy]` checks `core/`, `models/`, `providers/`, `services/`
(51 files, zero errors after fixes). UI + cli/tui/app: 81 errors in 13
files on the burn-down list (mostly untyped legacy dialogs); add
directories to `files` as they reach zero. Protocol optional methods in
`providers/base.py` now have default `[]` implementations so
capability-gated adapters are not abstract.
