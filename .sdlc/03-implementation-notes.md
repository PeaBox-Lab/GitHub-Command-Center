# 03 — Implementation Notes

Living notes from the Developer agent. Key conventions established during
the revamp (R1–R7) and guideline adoption (A1–A4):

- **Views:** lazy `module.build(app, tab)`; `BaseView` helpers (`card`,
  `section`, `tree`, `scrollable_text`, `FlowRow`, `empty_state`) own
  theming/spacing. Tables use `_ScrollableTree` (delegating wrapper,
  height=5 default, last column stretches).
- **Layout rule:** pack collapsing/clip-prone widgets (bottom-pinned
  bars, composers) *before* expanding siblings; text panes must declare
  explicit heights (default requested height ≈530px starves siblings).
- **Async:** `_run_background(kind, work, on_done)` → queue →
  `_poll_events` dispatch. `run_git` keeps its distinct payload because
  completion triggers refresh/discovery.
- **Forge:** `_queue_snapshots` + `_forge_inputs` preserve rows/inputs
  across refresh; collapsible sections keyed by queue kind.
- **Fonts:** `ui_font()`/`FONT_MONO` tokens only; scale applied before
  `CorporateStyleManager` configures ttk styles.
- **Registry:** modern specs + harvested Classic specs (data-only,
  lazy factory resolution in `local_git_gui`); singleton launches via
  `_launch_windows`; repo switch closes tracked windows.
- **mypy adoption (A3):** scoped in `pyproject.toml` `[tool.mypy]` to
  maintained surfaces; legacy domains/centers style debt is ratcheted
  via ruff per-file ignores with the burn-down tracked here — see
  `04-qa-code-review.md` for the current baseline counts.
