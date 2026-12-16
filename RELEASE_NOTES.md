# GitHub Command Center 3.122.0 Release Notes

Mypy ratchet release.

## What was reviewed
The declared mypy scope (`.sdlc/04-qa-code-review.md`) covered `core/`, `models/`, `providers/`, `services/` and `ui/views`. The UI audit found 48 remaining errors across 8 modules (shell 22, agent_prompts 15, task_workspaces 4, table_layout 2, agent_sessions 2, onboarding/command_palette/agent_readiness 1 each), and the CLI/TUI surfaces were unchecked.

## Changes
- **Mypy scope widened** in `[tool.mypy]` to all of `ui/`, plus `cli.py`, `cli_parser.py`, `cli_reports.py` and `tui.py` — **90 files, zero errors**, enforced in CI.
- **Real bugs fixed during the burn-down**:
  - The prompt library called `focus_set()` on a `StringVar` (would raise when pressing New) and stored its command preview as `self.command`, shadowing the Toplevel `wm_command` method — now `name_entry`/`command_text`.
  - Shell callbacks used late-binding inline lambdas for view shortcuts, favorites, profiles and nav hints; replaced with `functools.partial` and typed `_hint_event`/`_clear_hint_event`/`_open_view_event` helpers.
  - `_views`/`_launch_windows` are typed (`BaseView`, `tk.Misc`) so theme/refresh/lift calls are checked; `launch()` returns `None` explicitly on every early exit.
  - Agent services are narrowed to concrete types at construction; the task-workspace create flow narrows its optional plan.
- No feature changed; no account, telemetry or provider call during render was added.

## Deliberately deferred
MCP and legacy `app.py` mypy coverage (next slice), domains injection migration, Docker/xvfb hang localization (P5), and owner-gated publication/signing per `.sdlc/07-roadmap-and-final-status.md`.

## Compatibility
All v3.71-v3.121 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No provider call happens while a view renders.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.122.0.
