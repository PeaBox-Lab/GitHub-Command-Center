# Changelog

## v3.125.0
- Mypy ratchet extended to the centers layer: `centers/` (42 files) added to `[tool.mypy]` — 96 files, zero errors.
- Fixed `self.focus` shadowing `tk.Misc.focus()` in `accessibility_center.py` (renamed to `self.focus_var`); annotated `types`/`cur` dicts in `engineering.py`/`productivity.py`.
- Retained all cumulative features, seven-view navigation and single-source versioning.

## v3.124.0
- Mypy ratchet extended to the legacy Gen-0 shell: `app.py` is fully annotated (all method signatures typed; clean even under `--check-untyped-defs`) and in `[tool.mypy]` — 95 files, zero errors.
- `self.client` renamed to `self.github_client`: the old name shadowed a `tk.Misc` method, causing most of the 21 in-file errors measured under `--check-untyped-defs`.
- Legacy fixes found during the burn-down: `_load_all` now raises a handled `RuntimeError("Not connected")` instead of dereferencing `None` inside a worker thread; `new_repository`/`new_issue` capture a narrowed local client; fixed a pre-existing `KeyError: 'nav_fg'` in legacy `switch()` (palettes define `nav_text`) found by a live legacy-shell smoke. Modern shell, CLI dispatch (`mcp`/CLI subcommands) and seven-view navigation unchanged.
- Retained all cumulative features and single-source versioning.

## v3.123.0
- Mypy ratchet extended to the local MCP server: `mcp/` (`protocol.py`, `tools.py`, `cli.py`) is now in `[tool.mypy]` — 94 files, zero errors.
- `ToolContext` injectable services are now non-Optional fields with `default_factory` defaults. `__post_init__` preserves the previous tolerance: explicit `None` still gets a default service, custom-injected services are kept as-is, and preferences-derived session roots / prompt-library path are applied only to still-default instances. No tool behavior changed; MCP read-only/write-token/audit semantics are untouched.
- `_json()` typed as returning `dict` (all call sites pass report/asdict payloads) and the stdio serve loop annotates its `dict | None` response.
- Retained all cumulative features, seven-view navigation and single-source versioning.

## v3.122.0
- Mypy ratchet extended to the whole maintained surface: `ui/` (all views incl. the Forge mixins with typed host declarations), `cli.py`, `cli_parser.py`, `cli_reports.py` and `tui.py` are now in `[tool.mypy]` — 90 files, zero errors.
- Real issues fixed during the burn-down: the prompt library focused a `StringVar` instead of its Entry widget and stored `self.command`, shadowing the Toplevel `wm_command` method; shell keyboard/menu/button callbacks replaced late-binding lambdas with `functools.partial`/typed hint helpers; `_views` and `_launch_windows` are now typed (`BaseView`, `tk.Misc`); agent services are narrowed to their concrete types; the task-workspace create flow narrows its plan.
- Retained all cumulative features, seven-view navigation and single-source versioning.

## v3.121.0
- Split the 934-line Forge view behind its unchanged `build()` facade: `forge.py` (lifecycle, scrolling, snapshot/input preservation, browser/open boundary), `forge_alerts.py` (aggregated alerts panel) and `forge_queues.py` (provider panels, search, detail inspectors, review queues). Tests continue to patch `views.forge.webbrowser` through the facade's `_open_homepage`/`_open_selected_url`.
- Release SBOM now comes from the installed wheel environment (`cyclonedx_py environment`) instead of `requirements.txt`.
- Retained all cumulative features, seven-view navigation and single-source versioning.

## v3.120.0
- Split the 902-line `cli.py` into `cli_parser.py` (argparse definition) and `cli_reports.py` (report builders, `build_report`, `report_namespace`) while `cli.py` keeps its public entry point and re-exports for the TUI and app dispatcher. CLI tests now patch the module that owns each collaborator.
- Retained all cumulative features, seven-view navigation and single-source versioning.

## v3.119.0
- History commit details now load in the background (`git show` via the shell's queued `run_git_text` path) with a "Loading commit details…" placeholder and stale-response guarding, so selecting commits never blocks the UI thread on large changes. Selection preservation across refresh is unchanged.
- Retained all cumulative features, seven-view navigation and single-source versioning.

## v3.118.0
- Adopted the multi-agent SDLC guidelines (`AGENTS_GUIDELINES.MD`): new `.sdlc/` handoff artifacts (task board seeded from the revamp plan, concept/architecture, requirements & stories, implementation notes, QA review, test report, validation matrix, roadmap & final status).
- Moved the CLI/TUI smoke harnesses into `scripts/smoke_cli.py` / `scripts/smoke_tui.py` (workspace-relative), moved the user guide to `docs/USER_GUIDE.md` (references updated), and added `.env.example`.
- Quality ratchet: 349 unused imports removed repo-wide (with the `local_git_gui` injection hub restored and explicitly exempted — its imports are injected into domain modules), lazy-loader `__getattr__` false positives refactored to `importlib`, and documented per-file Ruff baselines for legacy one-liner style so `ruff check github_command_center tests scripts` passes repo-wide.
- mypy adopted scoped to `core/`, `models/`, `providers/`, `services/` (51 files, zero errors) with a CI step; UI/cli/tui burn-down (81 errors) tracked in `.sdlc/04-qa-code-review.md`. Fixes along the way: plugin-catalog fallback missing required `command`, legacy app async `exc` capture bug, Bitbucket/Azure `repository` attribute shadowing the protocol method (renamed `repository_name`), and ForgeProvider protocol defaults for capability-gated methods.
- Retained all cumulative features, seven-view navigation and single-source versioning.

## v3.117.0
- Changes composer moved below the file/diff panes and pinned to the bottom (packed first with `side="bottom"` so it always reserves its height): review first, commit last.
- Fixed the root cause of the previously clipped composer at minimum window sizes: the diff-preview and history-detail text panes now declare an explicit height (their default requested height was ~530px, starving everything packed after them), the file tree's minimum height is 3 rows (it expands when space allows), file actions use shorter labels in the wrapping FlowRow, and the split-pane sash is placed after packing at 55%.
- Retained all cumulative features, seven-view navigation and single-source versioning.

## v3.116.0
- Forge refresh now preserves loaded rows (with their browser URLs) and typed inputs — search query/scope and every detail-inspector number/tag survive refresh and theme changes without refetching. Failed loads clear their snapshot so Retry state is never masked by stale rows.
- Retained all cumulative features, seven-view navigation and single-source versioning.

## v3.115.0
- Forge review queues are now collapsible sections (▾/▸ toggle per queue, state preserved across refresh), so the long Forge page can be focused on the panels in use.
- Minimum-width column trims for Changes and History so headings and key values stay visible at 1080px.
- Docker/xvfb note: both the unbounded and bounded Linux GUI runs hung after dependency installation with no test output and were terminated; the CI xvfb job remains the reliable Linux GUI gate (see `REVAMP_PLAN.md`).
- Retained all cumulative features, seven-view navigation and single-source versioning.

## v3.114.0
- GUI fixes verified on every screen with screenshot captures at default and minimum window sizes: the header no longer overflows (short repository label with normalized path matching, shorter subtitle, compact Commands button, uniform padding, visual order matching tab order).
- Home now scrolls like Forge, so the portfolio is reachable at small heights; the History rail icon uses a glyph that renders on Windows (the previous clock glyph showed as a missing-glyph box).
- Tools Launch/Toggle-favorite buttons moved above the tree where the packer can never clip them; the categories list is themed and shorter. Changes file actions moved above the file tree into a wrapping FlowRow; Changes/History split panes start at a 55% sash so list panes are usable at minimum width; tree columns now stretch only on the last column with minimum-size-safe widths.
- Font scale is applied before the theme manager configures ttk styles, so scaled sizes take effect from the first frame.
- Retained all cumulative features, seven-view navigation and single-source versioning.

## v3.113.0
- Revamp Iteration 6 (see `REVAMP_PLAN.md`): the release workflow derives its version from `__version__` instead of hard-coded artifact names, actually executes ruff/bandit/pip-audit, and runs the packaging gate before `python -m build` so the gate's `dist/` cleanup can no longer delete the wheel before attestation/upload. CI quality job reordered likewise.
- Collapsed the shell's duplicated background runners (provider, fleet, task-workspace, alerts, agent scans, MCP audit) behind one `_run_background` helper with identical event payloads.
- Completed the font sweep for the legacy `features/domains` modules (18 files to `ui_font`/`FONT_MONO`).
- Rewrote `ARCHITECTURE.md` for the current four-generation reality.
- Retained all cumulative features, seven-view navigation and single-source versioning.

## v3.112.0
- Revamp Iteration 5 (see `REVAMP_PLAN.md`): accessibility preferences are wired into the shell — `font_scale` (via `set_font_scale`, clamped 0.85–1.75), `large_text` and `high_contrast` apply at startup and live-apply from the Accessibility centre, whose `reduce_motion` key mismatch is fixed to `reduced_motion`.
- Rail hints now also fire on keyboard focus; font sweep completed for UI dialogs and centres (32 files moved to `ui_font`/`FONT_MONO` tokens).
- Added shared `tests/conftest.py` fixtures (`gcc_app`, `wait_until`) for new tests.
- Repo hygiene: deleted shadowed duplicate centre modules (`branches.py`, `recovery.py`, `releases.py` — superseded by their packages) and untracked 172 junk files (`.pyc`, egg-info, test outputs).
- Retained all cumulative features, seven-view navigation and single-source versioning.

## v3.111.0
- Revamp Iteration 4 (see `REVAMP_PLAN.md`): Home's agent/fleet launchers moved into a collapsed "Workspace tools" section; Changes shows a clean-tree empty state and a danger-styled Discard button; History preserves the selected commit and its detail across refresh; Branches highlights the current branch and shows an explicit empty state; Sync explains when no remotes are configured; Forge rows open with Return as well as double-click.
- Bug fix found by the new tests: `GitService.text()` returned the display sentinel "Completed successfully." for empty stdout, so a clean working tree was parsed as a fake copied file in Changes. `text()` now returns the real (possibly empty) output; `CommandResult.output` keeps the sentinel for display surfaces.
- Retained all cumulative features, seven-view navigation and single-source versioning.

## v3.110.0
- Revamp Iteration 3 (see `REVAMP_PLAN.md`): 146 legacy commands harvested into the modern command registry under a "Classic" category, so Ctrl+K and the Tools view now find the full catalog (199 commands). Factories already registered in the modern catalog are skipped (one spec per factory); the legacy palette window remains available via "All classic commands".
- Tool launches are now singleton: relaunching a command focuses the existing window instead of stacking duplicates, and tracked windows close when the selected repository changes so they cannot act on a stale repository.
- Retained all cumulative features, seven-view navigation and single-source versioning.

## v3.109.0
- Revamp Iteration 2 (see `REVAMP_PLAN.md`): every modern table now has vertical and horizontal scrollbars via a delegating wrapper in `base.tree()`; callers are unchanged.
- Added `scrollable_text()` and attached scrollbars to the Changes diff preview, History detail and Sync remotes panes.
- Added the wrapping `FlowRow` button row and used it for Home quick actions and the 10-button portfolio controls, so they wrap instead of clipping at narrow widths.
- Moved the remaining hard-coded fonts in Changes/History/Sync/Tools views to the `ui_font`/`FONT_MONO` tokens.
- Retained all cumulative features, seven-view navigation and single-source versioning.

## v3.108.0
- Revamp Iteration 1 (see `REVAMP_PLAN.md`): single rail navigation replaces the duplicated rail+notebook tabs, with consistent page padding; Forge capability chips are capped with "+N more" and the rail hint no longer truncates.
- Accessibility contrast fixes: new per-theme `accent_fg` tokens used for accent buttons and selected rows/tabs (Midnight/High-contrast were 1.8:1/1.3:1 with white text), theme muted token in the command palette, and dark-theme health badge colors.
- Fixed a crash: `ensure_horizontal_scrollbar` now accepts the container argument six legacy centres pass, so those centres launch again.
- QA alignment: release scripts and contributor docs run pytest (not unittest discover), `keyring` is a declared core dependency, and CI gains an xvfb-run GUI job so Tk tests cannot silently skip on Linux.
- Added `scripts/capture_ui_screenshots.py` and saved captures of all seven views under `docs/screenshots/`.
- Retained all cumulative features, seven-view navigation and single-source versioning.

## v3.107.0
- Modern shell polish with all functionality retained: platform-aware font tokens (`ui_font`) replace hard-coded "Segoe UI" across the shell, Home, Forge and command palette (Helvetica Neue on macOS, DejaVu Sans on Linux).
- Unified theme accents: every theme's `accent` now matches its `header_accent` (Light/Dark moved to the indigo scale), and notebook tab padding is slimmer.
- Decluttered header (Commands/Help labels) and made the Forge view scrollable with a canvas, scrollbar and mousewheel support so all panels remain reachable at any window size.
- Retained all cumulative features, seven-view navigation and single-source versioning.

## v3.106.0
- Completed PyPI project metadata in `pyproject.toml`: SPDX `license = "MIT"` (build requires setuptools>=77, avoiding deprecation warnings), author, keywords, Trove classifiers (Windows/Linux/macOS, Python 3.10-3.13) and project URLs for homepage, repository, issues, changelog and documentation.
- Verified by building a wheel and inspecting its `METADATA` (License-Expression, Project-URL entries and classifiers all correct) and by asserting all four console entry points are callable.
- Documented PyPI Trusted Publishing (pending publisher, `pypi` environment, no committed tokens) in `packaging/README.md`. No package was uploaded in this release.
- Retained all cumulative features, seven-view navigation and single-source versioning.

## v3.105.0
- Added macOS CI (`macos-latest`, Python 3.11-3.13) running compile checks, CLI/TUI entry points and the non-GUI test subset, closing the first part of the Phase 0 platform gap.
- Added `scripts/generate_package_manifests.py`, an offline generator for winget, Scoop and Homebrew manifests, plus `packaging/README.md` with the release-to-package-manager checklist. Without a real checksum the templates carry an explicit placeholder.
- Rewrote the top of the README as a landing page: positioning, honest comparison table, a "What it does not do" section, pipx installation and macOS Tk notes.
- Added community files: Contributor Covenant `CODE_OF_CONDUCT.md`, bug/feature issue templates and a pull request checklist.
- Retained all cumulative features, seven-view navigation and single-source versioning.

## v3.104.0
- Pull request detail now appends up to 20 conversation comment rows after its reviews. Each row shows the commenter, the timestamp and the body collapsed to one line and capped at 240 characters.
- Comments come from the same `gh pr view --json` call as the summary and reviews, so no extra CLI call or network surface was added; comment rows keep the URL returned by the CLI for **Open selected**.
- Retained all cumulative features, seven-view navigation and single-source versioning.

## v3.103.0
- Added a capability-gated **Actions caches** panel to the Forge view. GitHub uses `gh cache list --json` to list cache ID, key, ref and size, with sizes formatted for readability.
- Cache rows carry no browser link because the CLI returns no URL; the panel reuses the normalized review-row shape and background provider boundary, loading only on **Load caches** with error/**Retry**.
- Extended the shared `ForgeProvider` contract and tests with `cache_list`; no credential is read or stored, and no provider call happens while a view renders.
- Retained all cumulative features, seven-view navigation and single-source versioning.

## v3.102.0
- Added a capability-gated **Workflow definitions** panel to the Forge view. GitHub uses `gh workflow list --json` to list workflow ID, name, state and file path.
- Workflow rows carry no browser link because the CLI returns no URL; the panel uses the shared normalized review-row shape and background provider boundary, loading only on **Load workflows** with error/**Retry**.
- Extended the shared `ForgeProvider` contract and tests with `workflow_list`; no credential is read or stored, and no provider call happens while a view renders.
- Retained all cumulative features, seven-view navigation and single-source versioning.

## v3.101.0
- Background workspace discovery no longer rebuilds the active view unless that view opts in. `BaseView` gains a `refreshes_on_discovery` flag (default off) and only Home enables it, so loaded Forge panels, typed queries and detail rows survive an unrelated repository scan.
- Added a Forge view regression test that loads a panel, delivers a discovery completion event and asserts the panel and its rows still exist.
- Retained all cumulative features, seven-view navigation and single-source versioning.

## v3.100.0
- Pull request detail now appends up to 20 review rows after its checks. Each row shows the reviewer, the review state and the comment collapsed to one line and capped at 240 characters; reviews come from the same `gh pr view --json` call, so no extra CLI call is made.
- Fixed a `JobService` lifecycle race: the worker now clears its process handle before publishing a terminal status, so a finished job can never be observed as `Failed`/`Completed` while still holding a live process. Added a repeated-run regression test.
- Retained all cumulative features, seven-view navigation and single-source versioning.

## v3.99.0
- Added a capability-gated **Pull request files** panel to the Forge view. GitHub uses `gh pr diff --name-only` to list changed files without patch text, capped at 200 entries.
- Reused the shared normalized detail widget and background provider boundary, so the file list loads only on an explicit **Load files** request and shows errors with **Retry**.
- Extended the shared `ForgeProvider` contract and tests with `pr_files`; no credential is read or stored, and no provider call happens while a view renders.
- Retained all cumulative features, seven-view navigation and single-source versioning.

## v3.98.0
- Added a capability-gated **My repositories** panel to the Forge view. GitHub uses `gh repo list --json` to list the signed-in user's non-archived repositories with name, description, visibility and primary language.
- Reused the shared normalized review-row shape and background provider boundary, so the portfolio loads only on an explicit **Load repositories** request and shows errors with **Retry**.
- Extended the shared `ForgeProvider` contract and tests with `repo_list`; no credential is read or stored, and no provider call happens while a view renders.
- Stabilized Forge view tests against background workspace discovery so an unrelated startup scan cannot rebuild an active panel mid-interaction.
- Retained all cumulative features, seven-view navigation and single-source versioning.

## v3.97.0
- Added a capability-gated **Release detail** inspector to the Forge view. GitHub uses `gh release view --json` to return one release summary row, a notes row and one row per asset with type and download count.
- Generalized the by-number detail widget to accept text identifiers as well as numbers, with tag validation that rejects whitespace, leading hyphens and values over 128 characters.
- Asset rows intentionally carry no browser link so selecting one cannot start a download.
- Extended the shared `ForgeProvider` contract and tests with `release_detail`.
- Retained all cumulative features, seven-view navigation and single-source versioning.

## v3.96.0
- Added a capability-gated **Actions run detail** inspector to the Forge view. GitHub uses `gh run view --json` to return one workflow-run summary row with conclusion, event and branch, followed by one row per job with its status.
- Only run and job metadata is requested; no log output is fetched.
- Reuses the shared by-number detail widget, background loader, validation, error/**Retry** and **Open selected** behavior.
- Extended the shared `ForgeProvider` contract and tests with `run_detail`.
- Retained all cumulative features, seven-view navigation and single-source versioning.

## v3.95.0
- Added a capability-gated **Issue detail** inspector to the Forge view. GitHub uses `gh issue view --json` to return one issue summary row with labels, followed by one row per comment with author and timestamp.
- Generalized the by-number detail widget so PR and issue inspectors share the same background loader, validation, error/**Retry** and **Open selected** behavior.
- Comment bodies are collapsed to one line and capped at 240 characters to keep the table readable.
- Extended the shared `ForgeProvider` contract and conformance tests with `issue_detail`.
- Retained all cumulative features, seven-view navigation and single-source versioning.

## v3.94.0
- Added four more capability-gated, read-only Forge panels: repository summary, Actions runs, releases and a numeric PR detail/checks inspector.
- GitHub uses `gh repo view --json`, `gh run list --json`, `gh release list --json`, and `gh pr view --json` plus `gh pr checks --json`; every panel loads only on an explicit user request through the background provider boundary.
- PR detail shows the PR summary row followed by its check rows; releases intentionally have no browser link because `gh release list` does not return URLs.
- All panels reuse shared normalized rows, error/**Retry** behavior and no credential reads. No query or CLI call happens while a view renders.
- Extended the shared `ForgeProvider` contract and conformance tests to cover the new methods.
- Retained all cumulative features, seven-view navigation and single-source versioning.

## v3.93.0
- Added an on-demand **Search** panel to the Forge view for providers that report the `search` capability. GitHub uses `gh search issues --json`, `gh search prs --json` and `gh search repos --json`.
- Added a fixed scope selector for Issues, Pull requests and Repositories; the query is passed as one argv value after `--`, never through a shell.
- Search results are normalized to the shared row shape and reuse background loading, error/**Retry** and **Open selected** / double-click behavior.
- No query is sent while the view renders, and no credential is read or stored by GCC.
- Retained all cumulative features, seven-view navigation and single-source versioning.

## v3.92.0
- Added an on-demand **My work** queue to the Forge view for providers that report the `my_work` capability. GitHub combines `gh issue status --json` and `gh pr status --json` into one read-only inbox.
- The queue shows type, bucket, number, title, state and author, and reuses the existing background loader, error/**Retry** behavior and **Open selected** action.
- Review queues now share one configurable renderer, so new read-only forge surfaces do not duplicate Tk code or provider calls during rendering.
- Retained all cumulative features, seven-view navigation, CLI-owned credentials and single-source versioning.

## v3.91.0
- Added an on-demand Issues queue to the Forge view for providers that report the `issues` capability; GitHub now uses `gh issue list` through the existing provider contract.
- Pull requests and issues now share one background loader and normalized row shape, with **Open selected** / double-click to open the chosen item in the browser.
- No forge call happens while the view renders; tokens remain in the owning CLI's credential store.
- Retained all cumulative features, seven-view navigation and single-source versioning.

## v3.90.0
- Added one shared open plan for saved workspaces, used by both the **★ Profiles** quick menu and the full manager.
- Blocked missing or non-Git profile destinations in the manager with the same checks already used by the shell.
- A saved profile with a missing branch now asks for confirmation before opening the repository without switching in both surfaces.
- Retained all cumulative features, local-only storage, dry-run gates and single-source versioning.

## v3.89.0
- Fixed split workspace profile storage: the full manager now reuses the unified shell's profile service, so saves, imports and deletes are visible in both places.
- Standalone legacy windows keep the original default store; no automatic migration or data overwrite was added.
- Retained all cumulative features, safety gates and single-source versioning.

## v3.88.0
- Repainted cached view containers immediately after a theme change, so no view keeps the previous background.
- Made specialist windows opened from the shell reuse the shell's active ttk theme instead of resetting shared styles to the hardcoded light palette.
- Retained all cumulative features, seven-view navigation and single-source versioning.

## v3.87.0
- Added `--key`, `--package` and `--keys-file` to `gccc plugins install`, so signature-required policies can be satisfied in the same offline invocation as `verify`.
- Made plugin install plans block when a manifest is already installed; overwriting now requires explicit `--replace` after reviewing the dry run.
- Retained all cumulative features, dry-run gates, local-only verification and single-source versioning.

## v3.86.0
- Made workspace profile import non-destructive by default: it merges by name, keeps unrelated local profiles, and only replaces everything after explicit confirmation.
- Refreshed the shell's **★ Profiles** menu as soon as the full manager closes, so saved changes are visible immediately.
- Normalized repository paths for active-profile matching and stored absolute paths for new profiles.
- Co-located shell profiles with the local preferences directory and retained all cumulative features and safety gates.

## v3.85.0
- Added a **★ Profiles** quick switcher to the unified shell: save, open and manage named repository + branch contexts without a new navigation view.
- Made profile opening check repository and branch health first; missing branches ask before opening without a switch.
- Fixed the legacy Workspace Profiles **Open** action, which referenced an unavailable window class.
- Retained all cumulative features, safety gates, and single-source versioning.

## v3.84.0
- Added four developer-focused color themes: Light, Dark, Midnight and High contrast.
- Added one-click and `Ctrl+T` theme cycling with local persistence and full shell repainting.
- Made the shell more self-explanatory with hover guidance, a visible shortcut bar and a clearer Help guide.
- Retained all cumulative features, safety gates, and single-source versioning.

## v3.83.0
- Added a local-first headless CLI (`gccc`) and portable stdlib-only terminal dashboard sharing the same report builders.
- Added the offline plugin catalog with manifest assessment, explicit trust policy, and dry-run installation.
- Added offline publisher verification: pinned non-secret key fingerprints, HMAC signature checks, and local SHA-256 package checks.
- Added VS Code, Cursor, and JetBrains editor adapters with safe merge and dry-run-then-apply writes.
- Retained all cumulative features, safety gates, and single-source versioning.

## v3.82.0
- Added Workspace Profile filtering and read-only health checks.
- Added Ready, Missing, Not a Git repository, and Branch missing statuses.
- Rebuilt README as a complete product, installation, help, architecture, safety, troubleshooting, validation, and contribution guide.
- Retained all cumulative features and release gates.

## v3.81.0
- Added Workspace Profiles for named repository/branch contexts with notes.
- Added JSON import/export and local atomic profile persistence.
- Added a Workspaces shortcut to the Local Git header.
- Added workspace profile service tests and retained all existing release gates.

## v3.80.0
- Routed all feature-domain process execution through the centralized process gateway.
- Closed the strict architecture gate with zero direct domain subprocess calls.
- Added process-boundary regression coverage and retained all cumulative functionality.

## v3.79.0
- Tightened architecture gates to the refactored shell/domain model.
- Added consolidated release-readiness validation and centralized artifact version discovery.
- Preserved deterministic packaging, security gates, compatibility, and cumulative functionality.

## v3.78.0
- Fixed release ZIP self-inclusion and added deterministic packaging gates.
- Added installable Python project metadata and console entry point.
- Added scoped 70% coverage policy plus release audit evidence and manifest generation.
- Added clean package-build/install gates to CI and release workflows.

## v3.77.0
- Added cross-platform CI and security gates.
- Added Ruff, Bandit, pip-audit, coverage, CodeQL, dependency review, and Dependabot automation.
- Added release SBOM, checksums, security evidence, and artifact provenance attestation.
- Added v3.77 CI/security regression tests while retaining all cumulative functionality.

## v3.76.0
- Removed 51 bare exception handlers and 341 broad `Exception` handlers from the audited baseline.
- Added a typed recoverable-error boundary and structured logging helper.
- Added regression gates requiring zero bare and zero direct broad exception handlers.
- Preserved cumulative application functionality and compatibility routes.

## v3.72.0
- Added interactive commit graph filters.
- Added stash diff and read-only conflict previews.
- Updated cumulative documentation.


## v3.71.0
- Added Git Log Visualizer with searchable graph, decorations and commit inspection.
- Added Stash Workbench with create/preview/selective stash/apply/pop/branch/drop workflows.
- Added Worktree Workbench with add/lock/unlock/move/remove/prune workflows.
- Retained Ref Compare and Revision Explain.
- Updated README, release notes and user guide while preserving cumulative v3.70 functionality.

## v3.70.0
- Added extracted Developer Quality, Code Search, Patch Series, Repository Metrics, Build Runner and Developer Artifacts
- Added async developer validation presets
- Added developer-tool regression tests
- Preserved architecture debt budgets and cumulative capabilities

## v3.68.0
- Added Developer Toolbox with changed-file, whitespace, commit and patch tools
- Added Git Object Query for cat-file/tree/path/object verification workflows
- Added developer-tool regression tests
- Preserved v3.67 architecture, navigation, async and validation foundations
- No intentional feature removals

## v3.67.0
- Added typed repository HealthSnapshot service for diagnostic/release evidence
- Added health snapshot automated tests
- Preserved v3.66 debt-reduced architecture and simplified navigation
- No intentional feature removals

## v3.66.0
- Consolidated the validated v3.63 debt-reduced baseline into the requested v3.66 release
- Preserved simplified nine-group navigation and compatibility aliases
- Preserved architecture, startup, reliability, accessibility, packaging and Windows validation gates
- No intentional feature removals

## v3.63.0
- Retired duplicate SyncCenter and ReleasePolicyCenter bodies
- Preserved functionality with compatibility aliases to extracted centers
- Simplified nine navigation groups to one primary plus two secondary actions
- Added plain-language action hints and usability policy
- Expanded Windows UI regression from four to six real screens
- Added UI usability regression tests and lower architecture budgets
- Retained all v0.1-v3.62 capabilities

## v3.62.0
- Retired eight additional duplicate legacy class bodies
- Added compatibility aliases to extracted Submodule/LFS/Clone/Bundle/Review/Release/Maintenance centers
- Added simplified nine-group primary navigation contract
- Tightened legacy line/class CI budgets
- Added debt and navigation regression tests
- Retained all v0.1-v3.61 user-facing capabilities

## v3.61.0
- Added Verified Update Center for version-policy and SHA-256 verification
- Added central release-policy evaluator
- Added release-gate workflow across CI, Windows validation and UI regression
- Enabled workflow_call for reusable validation workflows
- Retained v3.60 Authenticode hooks and architecture gates
- Retained all v0.1-v3.60 user-facing features

## v3.60.0
- Added async Submodule, Git LFS and Clone centers
- Added verified updater metadata and SHA-256 validation service
- Added update metadata generator
- Added optional Authenticode signing and verification hooks
- Tightened architecture regression budgets
- Retained the full v0.1-v3.59 user-facing feature set

## v3.59.0
- Removed twelve migrated duplicate legacy center class bodies
- Added thin compatibility aliases to extracted centers
- Removed synchronous GitHub subprocess wrappers from retired centers
- Routed remaining authentication diagnostics to the async GitHub center
- Added architecture regression gate and tests
- Replaced stale roadmap with v3.59/v3.60 completion plan
- Retained all v0.1-v3.58 user-facing features

## v3.58.0
- Extracted Review and Release Publish centers
- Migrated remaining PR checks/merge, workflow dispatch, issue creation and rerun workflows to JobService
- Rewired legacy Review, Release, Pull Request and Actions targets to extracted async centers
- Expanded Windows UI regression to instantiate real Changes, History, Review and Release Evidence screens
- Consolidated the v3.50-v3.60 hardening roadmap
- Retained all v0.1-v3.57 features

## v3.57.0
- Extracted Changes and History centers
- Added Async GitHub Network Center for gh/API operations
- Migrated GitHub repository, PR, issue, Actions, release and security queries to JobService center
- Added Windows UI regression matrix and JSON evidence
- Added architecture phase-4 tests/evidence
- Retained all v0.1-v3.56 features

## v3.56.0
- Extracted guarded Push & Pull Center into the sync domain
- Migrated pull/push/force-with-lease operations to JobService
- Extracted Git Bundle Center into the backup domain
- Migrated bundle create/verify to JobService
- Added phase-3 architecture tests and evidence
- Retained all v0.1-v3.55 features

## v3.55.0
- Extracted Branch Dashboard into `centers/branches/`
- Extracted Reflog Recovery dashboard into `centers/recovery/`
- Extracted Release Evidence into `centers/release/`
- Migrated release integrity fsck to JobService
- Rewired Command Palette targets to extracted phase-2 centers
- Expanded architecture migration tests/evidence
- Retained all v0.1-v3.54 features

## v3.54.0
- Extracted fetch, remote prune, and maintenance centers into `centers/sync/`
- Migrated real fetch/prune/fsck/gc/maintenance/commit-graph operations to JobService
- Rewired Command Palette targets to extracted async centers
- Added shared AsyncGitCenter base
- Added architecture-audit evidence script and async migration tests
- Retained all v0.1-v3.53 features

## v3.53.0
- Rebuilt table layout fix from supplied Pre-Commit Review screenshot
- Added global Treeview cell normalization for newline/tab spillover
- Added content-aware heading/cell width growth with width cap
- Added automatic horizontal overflow scrollbar handling
- Increased shared table row height
- Added responsive message-label wrapping helper
- Added regression tests for the shared layout contract
- Retained all v0.1-v3.52 features

## v3.52.0
- Added dedicated Windows validation workflow and JSON evidence
- Added accessibility regression test suite
- Added startup import performance profiler and CI budget
- Added StartupProfiler service and WINDOWS_VALIDATION.md
- Retained all v0.1-v3.51 features

## v3.51.0
- Added Accessibility & Display Center
- Added high-contrast and large-text preference support
- Added reduced-motion and enhanced focus-indicator preferences
- Added shared accessibility UI helpers and keyboard activation helper
- Added ACCESSIBILITY.md design baseline and tests
- Retained all v0.1-v3.50 features

## v3.50.0
- Added Public Release Readiness Center with score and JSON evidence
- Added public-release readiness service and update-policy service
- Added repository-grade SECURITY.md and CONTRIBUTING.md
- Expanded release/readiness/update/plugin test coverage
- Retained all v0.1-v3.49 features and major-version-3 decimal policy

## v3.49.0
- Added versioned plugin manifest model and validation
- Added explicit plugin permissions and executable allowlist
- Added local trusted-publisher/signature policy store
- Added SHA-256 plugin package verification
- Added canonical manifest payload and HMAC verification for local/test use
- Added Plugin Security Center and example manifest
- Added CI plugin-manifest audit and plugin security tests
- Retained all v0.1-v3.48 features

## v3.48.0
- Added recovery/reflog/reset integration tests
- Added rebase success/conflict-abort integration tests
- Added conflict index stage and resolution integration tests
- Added release tag/archive/bundle integration tests
- Added non-destructive RecoveryPolicy
- Added ReliabilityService performance probes and JSON report script
- Added CI reliability report artifact
- Retained all v0.1-v3.47 features

## v3.47.0
- Added PyInstaller Windows executable specification
- Added portable Windows ZIP builder
- Added Inno Setup installer definition
- Added SHA-256 release manifest generation and verification
- Added packaged-artifact smoke tests
- Added GitHub Actions Windows package workflow and artifact upload
- Retained all v0.1-v3.46 features

## v3.46.0
- Added task-based navigation taxonomy: Home, Changes, History, Branches, Sync, Review, GitHub, Release, Recover, Advanced
- Added reusable `ui/navigation.py` source of truth with searchable keywords
- Updated main navigation section terminology while preserving existing targets
- Added navigation model/search tests
- Retained the full Command Palette and all v0.1-v3.45 features

## v3.45.0
- Added reusable typed DiffService and unified patch parser
- Added side-by-side synchronized Visual Diff Center
- Added word-level replacement highlighting
- Added hunk staging and unstaging through cached patch apply
- Added diff unit and integration tests
- Retained all v0.1-v3.44 features

## v3.44.0
- Added Async Git Operations center powered by JobService
- Added reusable JobPanel with streaming output and cancellation
- Hardened JobService lifecycle and fixed stdout stream cleanup
- Added async center registry and tests
- Retained all v0.1-v3.43 features

## v3.43.0
- Added Windows/Linux GitHub Actions CI across Python 3.10 and 3.12
- Added compile, unittest, Ruff, Bandit, and pip-audit gates
- Added release-tag smoke workflow
- Added parser and safety-policy service modules
- Added domain registries for recovery, branch, and release centers
- Expanded automated test coverage across jobs, parsers, policies, registries, and Git helpers
- Retained all v0.1-v3.42 user-facing features

## v3.42.0
- Introduced `models/`, `services/`, `ui/`, and `centers/` package boundaries
- Added typed command and repository-state models
- Added central `GitService` and routed the legacy Git helper through it
- Added reusable cancellable `JobService`, atomic `PreferencesService`, and shared UI styles
- Added initial automated tests and `ARCHITECTURE.md`
- Retained all v0.1-v3.41 user-facing features

## v3.41.0
- Added Ref Verification Center
- Added Ignore Rule Batch Tester
- Added Fetch Preview Center
- Retained all v0.1-v3.40 functionality

## v3.40.0
- Added Show-Branch, Name-Rev and Object Growth Tracker
## v3.39.0
- Added Fixup/Squash Commits, Tracked File Flags and Revision Walk Lab
## v3.38.0
- Added Selective Stash, Worktree Move and Config Snapshot Compare
## v3.37.0
- Added Commit Message Audit, Revision Manifest and Branch Descriptions
## v3.36.0
- Added Protocol Diagnostics, Object Alternates and EOL Normalization
## v3.35.0
- Added Selective Clean, File Evolution and Remote Details
## v3.34.0
- Added Sparse Index, Maintenance Schedule and Format Inspector
## v3.33.0
- Added Lost & Found, Shallow Repository and Status Porcelain Explorer
## v3.32.0
- Added Change Statistics, Conflict Stage Explorer and Branch Rename Planner
## v3.31.0
- Added Merge Strategy Lab, Config Include Inspector and Pack Inventory
## v3.30.0
- Added Range-Diff, Refspec Lab and Git Notes Merge
## v3.29.0
- Added Git Subtree, History Rewrite Advisor and Attributes Audit
## v3.28.0
- Added Merge Commit Revert, Commit Graph/Pack Index and Diff Algorithm Lab
## v3.27.0
- Added Revert Queue, Git Log Query Builder and Index Inspector
## v3.26.0
- Added Git Replace, Merge Base and Commit Reachability
## v3.25.0
- Added Git Grep, Tree Comparison and Remote URL Audit
## v3.24.0
- Added Worktree Repair, Tag Manager Pro and Pathspec Explorer
## v3.23.0
- Added Switch & Restore, Rebase State Inspector and Git Describe
## v3.22.0
- Added Credential Redaction Audit, Ref Consistency and Release Branch Planner
## v3.21.0
- Added Dangling Object Recovery, Mailmap and Patch Identity
## v3.20.0
- Added Automated Bisect, Revision Archive and Commit Metadata
## v3.19.0
- Added Blame Explorer, Remote Prune Audit and Object Inspector
## v3.18.0
- Added Upstream Health, Release Evidence and Repository Locator
## v3.17.0
- Added Onboarding, Audit Pack and Safety Branch Manager
## v3.16.0
- Added Rules Audit, Commit Range Exporter and Branch Dashboard
## v3.15.0
- Added Pull Strategy Advisor, Detached HEAD Recovery and State Export
## v3.14.0
- Added Signature Audit, Release Comparison and Safe Branch Delete
## v3.13.0
- Added Cherry-Pick Queue, Asset Integrity and Local Release Archive
## v3.12.0
- Added Merge Preview, Reset Planner and Git Configuration
## v3.11.0
- Added Commit Templates, Patch Queue and Hook Audit
## v3.10.0
- Added Branch Protection Advisor, Favorites and Preflight Gates
## v3.9.0
- Added Force-with-Lease Safety, Advanced History Search and Bundle Inspector
## v3.8.0
- Added Stash Manager Pro, Safe Clean and Size Explorer
## v3.7.0
- Added Worktree Safety, Repository Doctor and Tag Audit
## v3.6.0
- Added rerere, remote branches, ignore/attributes and advanced clone
## v3.5.0
- Added sparse checkout, maintenance, notes and diff/merge tools
## v3.4.0
- Added interactive rebase, refs and historical browser
## v3.3.0
- Added partial staging and reflog recovery
## v3.2.0
- Major UI redesign

