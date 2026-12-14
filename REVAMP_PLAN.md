# GCC Revamp Plan — clean, simple, usable

**Status:** Iteration 6 shipped in v3.113.0 (2026-12-14); owner-gated items remain
**Constraint:** every current feature stays. This plan changes structure and
presentation only; the product roadmap in `PRODUCT_STRATEGY.md` is unchanged.

## Principles

1. **One way to do each thing.** One navigation, one command catalog, one
   theme/font token system.
2. **Nothing clips.** Every view works at the 1080×680 minimum size.
3. **State survives refresh.** Typed input, loaded rows and focus are not
   destroyed by background events or navigation.
4. **Discoverability over raw count.** 193 commands exist; the surface must
   make the right 5 obvious and the other 188 findable in one search.
5. **Proven per iteration.** Targeted tests → full suite → gates →
   screenshots, every release. No big-bang rewrites.

## What the audits found (2026-12-12, three parallel agents)

- **Architecture:** four UI generations coexist (legacy GitHub-first app,
  extracted `centers/`, 141-class `features/domains/` reached via a legacy
  palette, and the modern shell). Services layer is the healthiest part.
  `ui/shell.py` (1,144 lines) duplicates eleven thread+event boilerplate
  methods; `local_git_gui.py` injects ~200 names into domain modules.
  Tracked junk (163 `.pyc`, egg-info, test outputs) and three shadowed
  duplicate files are safe deletions.
- **UI/UX:** rail + notebook tabs duplicated navigation; white-on-bright-
  accent failures (Midnight 1.81:1, High-contrast 1.25:1); health badge
  colors were light-theme values on dark backgrounds; `base.tree()` and
  the Changes/History/Sync text panes had no scrollbars; a signature
  mismatch in `ensure_horizontal_scrollbar` crashed six legacy centres on
  launch; fixed column widths overflow at minimum size; accessibility
  preferences (`font_scale`, `reduced_motion`) were never wired to the shell.
- **QA:** release scripts ran `unittest discover` (190 tests) while CI ran
  pytest (~510) — a split-brain; the release workflow hard-coded version
  strings and ran the packaging gate after the build (deleting the wheel);
  GUI tests silently skip on headless Linux (no xvfb job); ~28 test files
  assert source text rather than behavior; domains layer is coverage-omitted.

## Iterations

### R1 — Shell declutter + Phase-0 correctness (v3.108.0, done)
- Single navigation: rail owns selection; content is a plain frame with
  consistent 10px page padding (notebook tabs removed).
- Scrollable Forge view; capability chips capped with "+N more".
- `accent_fg` tokens (AA contrast on bright accents), palette muted text,
  theme-aware health badge colors.
- Fixed `ensure_horizontal_scrollbar(tree, parent=None)` legacy crash.
- Release scripts + contributor docs now run pytest; `keyring` declared as
  a core dependency; xvfb GUI CI job added.
- Screenshot harness (`scripts/capture_ui_screenshots.py`) and first
  captures in `docs/screenshots/`.

### R2 — Scrollbars and overflow-proof views (v3.109.0, done)
- `base.tree()` now returns a delegating wrapper frame with vertical and
  horizontal scrollbars on the inner tree; callers (insert/bind/pack/custom
  attributes) are unchanged.
- `scrollable_text()` helper attached to Changes diff preview, History
  detail and Sync remotes panes.
- `FlowRow` wrapping button row used for Home quick actions and the Home
  portfolio controls (the 10-button row no longer clips).
- Remaining hard-coded fonts in Changes/History/Sync/Tools moved to
  `ui_font`/`FONT_MONO` tokens.
- Deferred within R2: Home outer scroll canvas, wrapping rows in
  Branches/Sync (same helper, next iteration with their view polish).

### R3 — One catalog (v3.110.0, done)
- 146 legacy commands harvested data-only into the modern registry as
  category "Classic" (module `local_git_gui`, factory names resolved
  lazily on launch; factories already registered in the modern catalog
  and duplicates are skipped, one spec per factory). Total catalog: 199.
- All launches route through `shell.launch` (repo gate, availability,
  recents/favourites learn classic usage).
- Singleton window registry: relaunching focuses the existing window;
  tracked windows close when the repository changes (stale-repo guard).
- The legacy palette window remains reachable via "All classic commands"
  until parity is proven in daily use; retiring it is a later, separate call.

### R4 — Per-view polish (v3.111.0, done)
- Home: agent/fleet launchers moved into a collapsed "Workspace tools"
  toggle section; primary Refresh/Load-forge actions stay visible.
- Changes: clean-tree empty-state row, danger-styled Discard button
  (`Danger.TButton`), clean row excluded from path selection.
- History: selection and detail preserved across refresh/search reloads.
- Branches: current branch highlighted with the accent tag; explicit
  no-branches row. Sync: "No remotes configured" guidance instead of a
  blank pane.
- Forge: Return opens the selected row (in addition to double-click and
  the Open selected button) in queues, search and detail inspectors.
- Bug found by the new tests: `GitService.text()` returned the display
  sentinel "Completed successfully." for empty stdout, so a clean tree
  parsed as a fake file row. `text()` now returns real joined output;
  `CommandResult.output` keeps the sentinel for display surfaces.
- Deferred within R4: History async loading (sync git remains, documented). Forge collapsible sections shipped in v3.115.0 (per-queue ▾/▸ toggle, state survives refresh); Forge row/input preservation across refresh shipped in v3.116.0. Changes composer repositioning shipped in v3.117.0 (bottom-pinned, pack-first; the clip root cause was the preview Text's ~544px default requested height).

### R5 — Tokens, accessibility, test hygiene (v3.112.0, done)
- Font-scale token wired shell-wide: `ui_font` honors `set_font_scale`
  (clamped 0.85-1.75); shell applies `font_scale`/`large_text`/
  `high_contrast` at startup and live-applies changes from the
  Accessibility centre (which now writes the correct `reduced_motion`
  key and `font_scale`).
- Rail hints fire on keyboard focus as well as hover.
- Font sweep completed for `ui/` dialogs and `centers/` (32 files moved
  to `ui_font`/`FONT_MONO`); legacy `features/domains` sweep deferred to
  the R6 migration (documented, values unchanged in behavior).
- `tests/conftest.py`: shared `gcc_app` fixture and `wait_until` helper
  for new tests; existing suites migrate gradually.
- Shadowed duplicate center modules deleted (packages supersede them);
  172 tracked junk files untracked (`.pyc`, egg-info, test outputs);
  `/summary2.txt` added to `.gitignore`.
- Deferred within R5: spacing-scale/wraplength refactor, duplicate
  navigation-model modules (still referenced by their own tests),
  `ARCHITECTURE.md` rewrite (tracked in R6).

### R6 — Platform & release hardening (v3.113.0, owner-gated items excepted)
- Release workflow: version derived from `__version__` (no hard-coded
  artifact names), ruff/bandit/pip-audit actually executed, packaging gate
  run **before** `python -m build` so its `dist/` cleanup can no longer
  delete the wheel/sdist before attestation/upload. CI quality job
  reordered the same way.
- Shell async boilerplate collapsed behind `_run_background` (provider,
  fleet, task-workspace, alerts, agent and MCP-audit runners share one
  thread+queue delivery path; `run_git` keeps its distinct payload).
- Domains font sweep completed (18 files to `ui_font`/`FONT_MONO`).
- `ARCHITECTURE.md` rewritten: four UI generations, layering, invariants,
  gate naming trap (`shell_lines` = `local_git_gui.py`).
- Docker/Linux xvfb validation: image pulls and installs fine, but the
  GUI pytest phase hung without output (>2h, terminated) — rerun bounded
  with `-u` + `pytest-timeout --timeout=60` started in v3.113.0; the CI
  xvfb job remains the reliable Linux gate until that lands.
- Still owner-gated: push/tag, PyPI publication, code signing/notarization,
  winget/Scoop/Homebrew submissions, `cli.py`/Forge splits.

## QA matrix (every iteration)

| Tier | When | Run |
|---|---|---|
| 0 | per change | Ruff on touched files; targeted pytest for touched views + shell suites (`test_modern_ui`, `test_unified_ux`, `test_navigation`, `test_shell_state`, `test_developer_themes`, `test_forge_view`) |
| 1 | per release | Full suite (`gc.disable()`), all four gates, CLI/TUI smoke, fresh screenshots of all seven views |
| 2 | pre-release | CI matrix incl. macOS + xvfb GUI job; Docker Linux GUI subset; wheel build + clean install smoke |

Screenshots: `python scripts/capture_ui_screenshots.py` (needs Pillow and an
interactive desktop; the app opens briefly, discovery stubbed, temp prefs).
