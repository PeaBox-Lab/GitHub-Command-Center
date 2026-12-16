# GitHub Command Center — Product Strategy, USP & Phased Roadmap

**Document status:** Strategic proposal (2026-11-27)
**Applies to:** v3.125.0 source
**Related docs:** `ROADMAP.md` (legacy, ends at v3.60), `ARCHITECTURE.md` (v3.42 baseline), `README.md`, `EXTENSIBILITY.md`, `PLUGIN_SECURITY.md`

**Implementation status (2026-11-28):**
- **UI revamp — done.** New local-first shell (`github_command_center/ui/shell.py`), seven stable views, lazy specialist centers, fuzzy/favorite/recent command palette, repository discovery/picker, persisted theme/last repository, keyboard navigation and accessible theming. Entry point now opens the new shell (`GCC_LEGACY_UI=1` restores the old one).
- **Modern shell polish — done (v3.107.0).** Platform font tokens (`ui_font`: Segoe UI on Windows, Helvetica Neue on macOS, DejaVu Sans on Linux) replace hard-coded families across the shell, Home, Forge and palette; every theme's `accent` now matches its `header_accent`; notebook tab padding is slimmer; the header's Commands/Help labels are decluttered; and the Forge view scrolls (canvas + scrollbar + mousewheel) so all twelve panels stay reachable at any window size. All features, commands and the roadmap are unchanged.
- **Revamp R1 — done (v3.108.0).** See `REVAMP_PLAN.md`: single rail navigation with consistent page padding, `accent_fg` contrast tokens, theme-aware health badges, legacy scrollbar crash fix, pytest in release scripts, keyring dependency, xvfb GUI CI job, and screenshot captures under `docs/screenshots/`.
- **Revamp R2 — done (v3.109.0).** Every modern table (`base.tree()`) now carries vertical/horizontal scrollbars behind a delegating wrapper; Changes/History/Sync text panes gained scrollbars via `scrollable_text`; Home quick actions and portfolio controls use the wrapping `FlowRow`; remaining view fonts moved to `ui_font`/`FONT_MONO` tokens.
- **Revamp R3 — done (v3.110.0).** 146 legacy commands harvested data-only into the modern registry as a "Classic" category (factories already registered are skipped, one spec per factory), so Ctrl+K and Tools find the full catalog; launches are singleton (existing window lifted/focused) and tracked windows close on repository switch.
- **Revamp R4 — done (v3.111.0).** Per-view polish: Home's agent/fleet launchers moved into a collapsed "Workspace tools" section; Changes gained a clean-tree empty state and a danger-styled Discard; History preserves selection/detail across refresh; Branches highlights the current branch and shows an empty state; Sync explains missing remotes; Forge rows open with Return as well as double-click. Also fixed `GitService.text()` returning the display sentinel "Completed successfully." for empty output, which made a clean tree parse as a fake copied file.
- **Revamp R5 — done (v3.112.0).** Accessibility preferences wired into the shell (font_scale via `set_font_scale`, large_text, high_contrast, `reduced_motion` key fixed) with live re-apply from the Accessibility centre; rail hints fire on keyboard focus; font sweep completed for `ui/` dialogs and `centers/` (32 files, legacy `features/domains` deferred to R6 migration); shared `tests/conftest.py` Tk/wait fixtures; shadowed duplicate center modules deleted and 172 tracked junk files (`.pyc`, egg-info, test outputs) untracked.
- **Revamp R6 — done (v3.113.0, owner-gated items excepted).** Release workflow derives its version from `__version__`, actually executes ruff/bandit/pip-audit, and runs the packaging gate before `python -m build` (which previously wiped the wheel); CI quality job reordered likewise. Shell background runners collapsed behind `_run_background`. Domains font sweep completed (18 files). `ARCHITECTURE.md` rewritten for the four-generation reality. Still owner-gated: PyPI publication, code signing/notarization, registry submissions, push/tag.
- **History async detail — done (v3.119.0).** Commit detail (`git show`) loads via the shell's background `run_git_text` path with stale-response guarding; the log list itself stays a fast debounced synchronous read.
- **CLI parser/report split — done (v3.120.0).** `cli.py` keeps its public entry point and re-exports (`main`, `build_parser`, `build_report`, `report_namespace`, constants for the TUI and app dispatcher) while the argparse definition moved to `cli_parser.py` and the report builders to `cli_reports.py`.
- **Forge view split + SBOM from wheel — done (v3.121.0).** The 934-line Forge view is now `forge.py` (lifecycle, scrolling, snapshots, browser boundary), `forge_alerts.py` and `forge_queues.py` behind the unchanged `build()` facade. The release workflow generates the CycloneDX SBOM from the installed wheel environment instead of `requirements.txt`.
- **Mypy ratchet to maintained surfaces + CLI/TUI splits verified (v3.122.0).** `[tool.mypy]` now also covers all of `ui/` (including the new Forge mixins with typed host declarations), `cli.py`, `cli_parser.py`, `cli_reports.py` and `tui.py` — 90 files, zero errors. Real issues fixed during the burn-down: `agent_prompts` focused a StringVar instead of its Entry and shadowed the Toplevel `wm_command` method, and shell callbacks now use `functools.partial`/typed helpers instead of late-binding lambdas.
- **Mypy ratchet to the MCP surface (v3.123.0).** `[tool.mypy]` now also covers `mcp/` (94 files total, zero errors). `ToolContext` service fields are non-Optional with `default_factory` defaults — `__post_init__` still tolerates explicit `None` and preserves custom-injected services (preferences session roots/prompts path are applied only to still-default instances); `_json` is typed as returning `dict`; the stdio loop annotates its `dict | None` response.
- **Mypy ratchet to the legacy Gen-0 shell (v3.124.0).** `app.py` is now fully annotated (every method signature typed, so bodies are checked even under `--check-untyped-defs`) and in `[tool.mypy]` — 95 files, zero errors. `self.client` (which shadowed a `tk.Misc` method and caused most errors) renamed to `self.github_client`; `_load_all` raises a handled `RuntimeError` instead of dereferencing `None`; a pre-existing `KeyError: 'nav_fg'` in legacy `switch()` fixed to the palettes' `nav_text` key (found by a live legacy-shell smoke).
- **Mypy ratchet to the centers layer (v3.125.0).** `centers/` (42 files) added to `[tool.mypy]` — 96 files total, zero errors. Fixed `self.focus` shadowing `tk.Misc.focus()` in `accessibility_center.py` (renamed to `self.focus_var`); annotated `types` and `cur` dicts in `engineering.py` and `productivity.py`. All center dialogs retained; modern shell, seven-view navigation and CLI/MCP dispatch unchanged.
- **Theme consistency — done.** Cached view containers repaint with the active palette, and legacy centers opened from the shell reuse the shell's ttk theme instead of resetting shared styles to the hardcoded light palette.
- **Functionality/UX pass — done.** Guided Changes and Sync flows, readable Git status labels, staged/worktree diff preview, draft-message preservation, safe push confirmation, credential redaction, repo-picker clone/empty state, provider error/retry state, active-view-only refresh, theme-aware shell chrome, and a repo guard that stops tools running against the app's own directory. Fresh full suite: 273 passed, 1 skipped.
- **Phase 0 — largely done.** MIT `LICENSE`, `.gitignore`, single-source version via `github_command_center/__init__.py` (pyproject uses dynamic version), drift guard test, fixed `webbrowser`/auth gate/legacy title/theme persistence, Windows LF-safe patch staging in `GitService`, typed error boundaries, pytest testpaths. Fresh full suite: 253 passed, 1 skipped.
- **Phase 1 foundation — done.** First-run/local-only setup wizard, persisted workspace roots and setup completion, reusable portfolio snapshot service, Home portfolio with local health plus on-demand PR/CI status, and a command-palette entry to rerun setup. Fresh full suite: 282 passed, 2 skipped.
- **Phase 2 foundation — done.** `github_command_center/providers/` defines `ForgeProvider`, `ToolProvider` and `AppLauncher`, with GitHub, GitLab, GitHub Enterprise Server, Gitea/Forgejo/Codeberg, Azure DevOps and Bitbucket Cloud/Data Center adapters, entry-point discovery, normalized review rows, capability-gated Forge actions, and shared conformance tests.
- **Phase 2 connection settings — done.** Local-only, non-secret connection context for self-hosted hosts and Azure projects; credentials stay in each CLI's own store. No provider call is made during view rendering.
- **Phase 3 fleet foundation — done.** Dry-run-first multi-repository status, fetch, pull, push and branch creation with parallel local Git inspection, per-repository skip reasons, a reviewable results table, JSON export and a Home/palette entry point. Dirty, divergent and unpublished worktrees are refused before any mutating command.
- **Phase 3 fleet commands and recipes — done.** Added argv-only `exec` and tracked-file `grep`, plus local named recipes with reviewable GitHub Actions YAML export. No shell is implied for user commands.
- **Phase 3 workspace groups — done.** Named groups carry tags, notes, nested discovery roots and explicit repositories, with local-only save/apply, relative-path JSON export suitable for Git tracking, and merge-on-import. They are reachable from Home and the command palette without adding a navigation view.
- **Phase 3 task workspaces — done.** Dry-run-first plans create one isolated branch and worktree per safe repository, skip dirty/divergent/conflicting sources with reasons, and generate a relative-path `.code-workspace` file only for successful worktrees. Work runs off the Tk thread; no forge or network call is involved.
- **Phase 3 aggregated forge alerts — done.** The Forge view offers an on-demand Load alerts action that aggregates Dependabot and code-scanning alerts through capable providers, normalizes rows across forges and shows per-provider issues instead of hiding failures. No provider call happens during rendering.
- **Phase 3 forge review queues — done.** The Forge view now offers on-demand pull-request and issue queues for capable providers, normalized to one row shape, with **Open selected** to visit the chosen item in the browser. Loading runs in the background, and no provider call happens while views render.
- **Phase 3 my-work inbox — done.** GitHub's `gh issue status` and `gh pr status` JSON inboxes are flattened in the adapter into one on-demand **My work** queue for assigned, authored and review-requested items. It reuses the background loader, error/retry behavior and browser-open action without adding a navigation view or reading credentials.
- **Phase 3 forge search — done.** The Forge view offers a read-only **Search** panel for issues, pull requests and repositories through `gh search --json`. Queries are passed as a single argv value after `--`, run only on user request, and normalized to the same row shape before opening in a browser.
- **Phase 3 daily-use read-only batch — done.** The Forge view adds **Load repository** (`gh repo view --json`), **Load actions** (`gh run list --json`), **Load releases** (`gh release list --json`) and a numeric **Pull request detail** inspector (`gh pr view --json` plus `gh pr checks --json`). All are capability-gated, user-initiated and background-loaded, with error/**Retry** and no credential reads. Releases have no browser link because the list command does not return URLs.
- **Phase 3 issue detail — done.** A numeric **Issue detail** inspector uses `gh issue view --json` to show the issue summary with labels followed by its comments. It reuses the generalized detail widget and the same background, error/**Retry** and browser-open boundaries as PR detail; comment bodies are collapsed and capped so a single comment cannot flood the table.
- **Phase 3 Actions run detail — done.** A numeric **Actions run detail** inspector uses `gh run view --json` to show a workflow run with its conclusion, event and branch followed by one row per job. It reuses the generalized detail widget and requests only run/job metadata, never log output.
- **Phase 3 release detail — done.** A **Release detail** inspector takes a release tag and uses `gh release view --json` to show the release summary, its notes and its assets. Tags are validated as a single no-whitespace argv value, and asset rows deliberately carry no browser link so selecting one cannot trigger a download.
- **Phase 3 repository portfolio — done.** A **My repositories** panel uses `gh repo list --json` to list the signed-in user's non-archived repositories with name, description, visibility and primary language. It reuses the normalized review-row contract, loads only when **Load repositories** is pressed and never reads a token.
- **Phase 3 PR files — done.** A **Pull request files** panel uses `gh pr diff --name-only` to list changed files without patch text, capped at 200 entries. It reuses the generalized detail widget and background provider boundary.
- **Phase 3 PR reviews and job lifecycle — done.** Pull request detail now appends up to 20 review rows (author, state, collapsed comment) and 20 conversation comment rows (author, timestamp, collapsed body) from the same `gh pr view --json` call, and `JobService` clears its process handle before publishing a terminal status, so observers never see a finished job with a live process.
- **Forge view state preservation — done.** Background workspace discovery refreshes only views that opt in (`refreshes_on_discovery`, enabled by Home), so loaded Forge panels, typed queries and detail rows survive an unrelated scan.
- **Phase 3 workflow definitions — done.** A **Workflow definitions** panel uses `gh workflow list --json` for workflow ID, name, state and path. Rows have no browser link because the CLI returns no URL, and the panel loads only on request.
- **Phase 3 Actions caches — done.** An **Actions caches** panel uses `gh cache list --json` for cache ID, key, ref and human-readable size. It is read-only (deletion stays in the CLI), loads only on request and has no browser links.
- **Phase 4 agent config detection — done.** A local-only scanner detects `AGENTS.md`, `CLAUDE.md`, `.claude/`, Copilot, Cursor, Aider, Gemini and Windsurf instructions, marks repositories agent-enabled and exposes a Home/palette "Agent readiness" center with JSON export. No Git command or network call is involved.
- **Phase 4 agent attribution — done.** A read-only Git service parses `Co-authored-by`, `Generated-by`, `Authored-by` and `Assisted-by` trailers plus bot authors, reporting agent-authored share, agents, files touched and recent samples in a Home/palette center with JSON export.
- **Phase 4 prompt library — done.** Local, non-secret JSON recipes support global or repo-scoped prompts, tags, `{{repo}}`/`{{branch}}`/`{{task}}`/`{{name}}` rendering, argv-only command previews, clipboard copy and merge-on-import. No agent is launched and no credential is stored.
- **Phase 4 agent sessions — done.** A local-only log watcher tails Claude Code, Codex, Copilot, Gemini and Aider session files, associates them with portfolio repositories, masks obvious secrets and shows source attribution. Custom log folders are non-secret preferences. The panel never inspects processes, runs Git, launches an agent or calls a forge.
- **Phase 4 local MCP server — done.** `gccc-mcp` (also `github-command-center mcp`) serves newline-delimited JSON-RPC over stdio with 11 read-only tools. Mutating fleet and task-workspace tools are opt-in via `--allow-writes` and still require a per-call, argument-bound, single-use human approval token. No forge, account or network call is involved.
- **Phase 4 MCP audit trail — done.** Every tool call appends a sanitized JSON line to a bounded local audit file, including client name, outcome, approval decision, duration and masked arguments; approval tokens are never written. A Home/palette "MCP activity" viewer reads the log off the Tk thread and offers refresh, JSON export and clear. The trail is for human review, not telemetry.
- **Phase 5 local CLI — done.** `gccc` (also `github-command-center <command>`) exposes `status`, `where`, `doctor`, `grep`, `sync`, `task`, `agents`, `prompts`, `plugins`, `editor` and `audit` through the same services as the desktop shell. Every command supports `--json`; mutating plans are dry-run until `--apply`, and only `sync --apply` can contact a Git remote. No forge call, agent launch, account or telemetry is involved.
- **Phase 5 terminal dashboard — done.** `gccc-tui` (also `gccc tui`) is a portable, stdlib-only dashboard that calls the same report builders as the CLI. Panels load only on user command, show a stable active marker, and require a reviewed dry-run plan plus explicit confirmation before `apply`. No curses, forge call, agent launch, account or telemetry is involved.
- **Phase 5 offline plugin catalog — done.** `gccc plugins list|verify|install` discovers bundled reference, user and project manifests, assesses them with the existing security and trust services, and copies reviewed manifests only after a dry run plus `--apply`. No download, execution, signing or implicit trust is involved.
- **Phase 5 editor adapters — done.** `gccc editor vscode|cursor --target REPO` plans argv-only, read-only/dry-run GCC tasks in `.vscode/tasks.json`, and `gccc editor jetbrains --target REPO` plans safe Shell Script run configurations in `.idea/runConfigurations/`. Both preserve existing settings, write only after a reviewed plan plus `--apply`, and have no subprocess, network, forge call or agent-launch surface.
- **Phase 5 offline publisher verification — done.** `gccc plugins trust` pins only SHA-256 fingerprints of user-supplied publisher keys; `gccc plugins verify --key [--package]` checks HMAC signatures and local package digests, and failed verification blocks installation even with `--apply`. No remote marketplace client, download, key storage, execution or implicit trust is involved.
- **Phase 5 plugin install safety — done.** `gccc plugins install` reuses the same `--key`, `--package` and `--keys-file` flags, so signature policy can be satisfied locally, and overwriting an installed manifest requires explicit `--replace` after reviewing the dry-run plan.
- **Still open from Phase 0:** packaged/notarized macOS artifact, documented policy for generated JSON evidence, and conversion of remaining source-text tests into behavioral tests. macOS CI smoke (compile + CLI/TUI + non-GUI tests) and offline winget/Scoop/Homebrew manifest generation shipped in v3.105.0. PyPI project metadata (SPDX license, classifiers, project URLs) shipped in v3.106.0; actual PyPI publication still needs owner account/trusted-publisher setup.
- **Phase 3 profile switching — done.** A local **★ Profiles** quick menu saves, lists and opens named repository + branch contexts from the unified shell, with health checks and no additional navigation view.
- **Phase 3 profile safety — done.** Import merges by default and only replaces profiles after explicit confirmation; the quick menu refreshes when the manager closes; active-profile matching normalizes repository paths and uses the preferences directory. The full manager reuses the shell's profile service, so both surfaces read and write one local store. Both surfaces also share one read-only open plan: missing or non-Git repositories are blocked and a missing branch needs confirmation before opening without switching.
- **Deferred:** optional signed index import from a user-supplied local file (nonessential for local-first workflows).
- **Next:** team/enterprise policy surfaces, only when requested.

---

## 0. Executive summary

GitHub Command Center (GCC) is already a substantial product: a **local-first, stdlib-only Python/Tkinter desktop app** with 193 palette commands, deep Git engineering and recovery tooling, a plugin trust model, and serious release engineering (CI matrix, CodeQL, SBOM, signed/attested artifacts). That is a rare foundation.

It is also at an inflection point. Three things hold it back from being "the best tool for all developers":

1. **Identity mismatch** — the brand says *GitHub*, but the real product is a *Git command center* whose strongest differentiators are local Git depth and safety. The legacy shell even blocks Local Git until a GitHub token is entered.
2. **Breadth over depth** — 193 commands are impressive, but many are thin wrappers or advisory previews. The market rewards a few magical workflows more than a long command list.
3. **No ecosystem surface** — no CLI, no MCP server, no provider abstraction, no second forge, no agent-awareness. Those are exactly where the 2026 market is moving.

**The winning wedge:** nobody owns *local-first + deep Git safety/recovery + multi-forge + agent-aware* in one free desktop tool. GitKraken owns multi-forge but is subscription/account-based and paywalls private repos. GitHub Desktop is free but shallow and GitHub-only. BranchBay is local-first and multi-forge but paid and not agent-aware. Orchardist/atlas are agent-aware but narrow. GCC can be the intersection.

**Recommended target positioning:**

> **The local-first command center for Git.** One free, open-source desktop app for daily commits, deep repository surgery and recovery, pull requests across every forge, and AI-agent work — with no account, no telemetry, and no subscription.

**Strategic sequence:** fix trust and first-run (Phase 0) → define one magical workflow and an ICP (Phase 1) → abstract providers and add GitLab/Gitea/Bitbucket/Azure (Phase 2) → fleet/multi-repo ops (Phase 3) → agent-aware + MCP (Phase 4) → CLI/TUI/IDE/plugin ecosystem (Phase 5) → team/enterprise and sustainable revenue (Phase 6).

Do **not** try to be "for all developers" on day one. Win expert Git users with recovery and safety, then expand outward through the phases. That is the path to "best for everyone."

---

# PART 1 — Current state of the codebase

## 1.1 What GCC actually is today

| Dimension | Reality |
|---|---|
| Type | Python 3.10+ desktop GUI (Tkinter/ttk), stdlib-only runtime; optional `keyring` |
| Platforms | Windows and Linux launchers shipped; macOS works in principle but is untested/unpackaged |
| Size | 110 Python files, 18 bounded feature domains, 44 "center" modules, 238 test functions |
| Command surface | 193 commands in `Ctrl+K` palette (`features/domains/workspace_productivity.py`) |
| Quality gates | Architecture, security, packaging, release-readiness gates; CI on Ubuntu+Windows × Python 3.10–3.13; CodeQL; dependency review; SBOM; attestations |
| Version | `__version__ = "3.125.0"` authoritative in `github_command_center/__init__.py`; installer and CLI agree |

## 1.2 What it can achieve **now** (verified from source)

### Daily Git — genuinely working
- Choose/init/open a repository; working-tree table with state/file columns
- Stage selected / stage all / unstage / commit
- Fetch with prune, pull with `--ff-only`, push
- Diff viewer with word-level annotation
- **Hunk-level / partial staging** (`diff_service.py`, `PartialStagingCenter`)
- Discard tracked changes with confirmation; clean preview + confirmed clean
- Branch create/switch/merge/delete, stash save/pop, annotated tags + tag push, remotes
- Six live tabs: History, Branches, Stash, Tags, Remotes, Conflicts
- `Ctrl+K` palette, `F5` refresh, `Ctrl+Enter` commit

### Advanced Git — the real differentiator
- Graphical commit history and interactive commit graph with filters
- Blame explorer, historical repository browser, revision explainer, ref/revision comparison
- Git object query/inspection, pack/cache and object-growth tracking
- Worktree workbench (add/lock/unlock/move/remove/prune)
- Stash workbench with preview/apply/pop/branch/drop and selective paths
- Remote branch center, unified ref browser, reflog browser
- Merge preview, merge strategy lab, conflict stage explorer
- Submodules, Git LFS, clone, bundle create/verify
- Async/long operations via `JobService` with streaming output and cancellation

### Recovery and safety — best-in-class
- Reflog recovery, dangling-object recovery, lost & found center, detached HEAD recovery
- Reset/rebase/cherry-pick **recovery planners** (generate safe commands rather than blindly executing)
- Automatic safety branches `gccc-backup/<purpose>-<timestamp>`
- Typed policy functions: `assess_branch_delete`, `assess_history_rewrite`, `choose_recovery`
- Conservative release/update policies, read-only health and readiness checks

### GitHub — two paths
1. **Legacy REST dashboard** (`github_api.py`): PAT auth, optional OS keyring storage, dashboard stats, repository list/search/sort, create repo, create issue, activity feed, insights, rate limit.
2. **Modern `gh` CLI async centers**: repo details, PRs, issues, workflow runs, releases, Dependabot/code-scanning/secret-scanning alerts, PR checks, squash merge + delete branch, workflow dispatch, issue create, failed-run rerun, `gh auth status`.

### Workspaces, plugins, developer tools
- Named workspace profiles with repo/branch/notes, save/open/import/export, filter-as-you-type, health states (Ready / Missing / Not a Git repo / Branch missing)
- Plugin manager + security center: manifest validation, permissions, executable allowlist, HMAC/SHA-256 helpers, local publisher trust
- Developer presets: pytest, compile-all, ruff, bandit, pip-audit, git whitespace, code search, patch export, repository metrics
- Accessibility: high contrast, large text, reduced motion, focus indicators; corporate light/dark themes
- Release tooling: evidence center, publish center, asset integrity, local archives, release comparison, SHA-256 verified updates

## 1.3 Honest limitations (must be fixed before marketing)

| Issue | Impact | Severity |
|---|---|---|
| `webbrowser` used at `app.py:252` but never imported | "Open on GitHub" likely crashes | Bug |
| Legacy `switch()` blocks Local Git until GitHub connected | Contradicts "local Git works independently" claim | Product |
| Theme preference not persisted; `_toggle_theme()` label may not refresh | Polished feel broken | UX |
| `last_repo` read but never written | No true resume | UX |
| Two UI generations (legacy GitHub dashboard vs Local Git shell), stale "3.2" window title | Confusion, maintenance cost | Architecture |
| `local_git_gui.py:198-208` injects symbols into feature modules at runtime | Hidden dependencies, hard-to-debug failures | Architecture |
| Coverage omits `features/domains/*` and `local_git_gui.py` — i.e. most user-facing UI | 70% gate is misleading | Quality |
| ~28 of 56 test modules assert source/config text rather than behavior | Tests don't prove features work | Quality |
| Gate artifacts (`security-gate.json` etc.) stale; two broad `except Exception` handlers exist in `ui/styles.py` and `services/job_service.py` | Gates would fail if rerun | Trust |
| Version literals scattered: 3.47.0, 3.81.0, 3.82.0, "3.83" | Release confusion | Trust |
| Docs layered across v3.1/v3.42/v3.53/v3.59/v3.64/v3.72 baselines | New users can't tell what's current | Trust |
| 173 generated `.pyc`/`egg-info`/test-output files tracked in git | Repo noise, slow clones | Hygiene |
| No LICENSE file | Blocks adoption and enterprise use | Blocking |
| No macOS CI/package; no CLI, no MCP, no non-GitHub forge | Limits market | Strategic |

**Bottom line:** the engine is strong; the *product packaging around it* is not yet launch-ready.

---

# PART 2 — Market analysis (2026)

## 2.1 Competitor landscape

| Tool | Price | Forges | Local-first | Deep Git/recovery | Agent-aware | Extensible |
|---|---|---|---|---|---|---|
| **GitHub Desktop** | Free, MIT | GitHub only | Yes | No graph, no recovery | Copilot only | No |
| **Sourcetree** | Free | Bitbucket-focused | Yes | Graph + rebase, no merge tool | No | Limited |
| **GitKraken Desktop** | Free public/local; $120/user/yr private | GitHub, GitLab, Bitbucket, Azure + self-hosted (higher tier) | Account at onboarding | Graph, rebase, merge tool, undo | Paid AI | Workspaces, CLI |
| **Tower** | $69–129/user/yr | Many incl. self-hosted | Yes | Undo, conflict wizard, worktrees | No | No |
| **Sublime Merge** | $99 one-time / $75yr business | None (pure Git) | Yes | Excellent diffs, graph, merge tool | No | Custom commands |
| **BranchBay** | $20 for 2 computers, no subscription | 10+ hosts incl. self-hosted | Yes, no account | Native Rust GPU graph | No | Profiles/IDE manager |
| **Gitorii** | Open source CLI | 9 hosts | Yes | 44 commands, 158 subcommands | No | CLI-first |
| **GitPort** | Waitlist / Pro | GitHub, GitLab, Gitea, Codeberg, Forgejo | Web | PR queue, notifications | No | Limited |
| **metarepo / soko / hrd / multi-repo** | Free OSS | Git hosts via config | CLI/TUI | Fleet git ops, worktrees | No | Config-driven |
| **orchardist / atlas** | Free OSS | GitHub | Local-first TUI/web | Worktrees, PRs, tmux, Claude sessions | **Yes** | Local SQLite |
| **GCC (today)** | Free | GitHub | **Yes** | **Yes — best recovery story** | No | Plugin trust model |

## 2.2 2026 signals that matter

- **85.1%** of devs use GitHub personally, **56.0%** at work; GitLab **31.3%** at work; Bitbucket and Azure DevOps **11.4%** each (JetBrains Developer Ecosystem 2026). Ignoring non-GitHub forges caps the market by ~40%.
- **90.7%** use Git; **66.5%** run version control from IDE/editor and **66.5%** from terminal. A single GUI must coexist with CLI and IDE surfaces.
- **40%+ of PRs** now start with an agent's first draft (GitHub Octoverse 2026, up from 17% in March); agent-config repos log **8×** commits. Agent visibility is the fastest-rising unmet need.
- Stacked PRs launched July 2026 — 264k devs used them by September. Review workflows are changing fast.
- **MCP** is now 5.4% of new dev-tool launches; AI agents 9.8%. A Git tool without an MCP surface will be invisible to agent-first developers.
- **51.3%** of 2026 dev-tool launches are free. Free local core is table stakes; paid value must be team/scale/enterprise.
- Developers distrust vague marketing; the repo, README, docs, changelog and honesty about limitations are the real marketing.

## 2.3 The white space

No single tool currently combines:

1. **Local-first, no account, no telemetry, no subscription**
2. **Expert-grade Git + recovery safety** (not just a commit button)
3. **One UI across all major forges and self-hosted instances**
4. **Agent-workflow visibility and MCP access**
5. **A real, secured plugin/provider extension system**
6. **GUI + CLI + TUI from one engine**

That intersection is GCC's opportunity.

---

# PART 3 — USP and positioning

## 3.1 Positions to own

| Pillar | Claim | Proof in today's code | Gap to close |
|---|---|---|---|
| **Local-first trust** | "Your repos never leave your machine unless *you* push" | Stdlib-only runtime, no telemetry, keyring tokens, local SQLite | OAuth/device flow, per-repo approval UI, public threat model |
| **Deep Git without memorization** | "Reflog recovery, worktrees, object surgery — in a GUI" | Recovery centers, safety policies, `gccc-backup/*` branches, 193 commands | Fewer, sharper workflows; guided "fix it for me" |
| **Every forge, one cockpit** | "GitHub is one provider, not the product" | `gh` integration today | `ForgeProvider` abstraction; GitLab/Gitea/Bitbucket/Azure adapters |
| **Agent-aware** | "See what your agents changed before you review" | — | Agent config detection, session panel, commit attribution, stacked PR queue, MCP |
| **Extensible by design** | "Add a forge or tool without forking" | Plugin manifest, trust store, allowlist | Entry-point registry, capability API, marketplace |

## 3.2 Tagline candidates

1. **"One cockpit for every repository, every forge, every agent."**
2. **"Git mastery without memorization."**
3. **"Local-first. Forge-agnostic. Agent-aware."** ← recommended for docs/footer
4. **"The command center that stays on your machine."**
5. **"From reflog panic to one click."** (recovery campaign)

## 3.3 Why GCC beats each alternative — honest comparison

- **vs GitHub Desktop:** same free/local ethos, but GCC adds a commit graph, hunk staging, worktrees, reflog recovery, object inspection and (after Phase 2) non-GitHub forges. GitHub Desktop wins on simplicity for absolute beginners; GCC wins the moment a user asks "why did my commit disappear?"
- **vs GitKraken:** no account, no paywall for private repos, no subscription, no telemetry. GitKraken wins on polished graph and team cloud workspaces today; GCC wins on trust and recovery depth.
- **vs Tower/Sublime Merge:** free and cross-platform including Linux; Tower/Sublime have no Linux build (Sublime does, but no forge integration) and are paid.
- **vs BranchBay:** free and open source with a plugin system and agent/MCP roadmap; BranchBay is currently more polished and native, but narrower on deep Git recovery.
- **vs Gitorii/metarepo/soko (CLI):** same fleet ambitions, but GCC gives a GUI and safety policies; those tools are scriptable and lighter — which is why GCC should ship its own CLI in Phase 5.
- **vs orchardist/atlas:** GCC covers the whole Git lifecycle and every forge; those tools focus on worktrees/PRs/todos and agent sessions. Their agent-session UI is the design reference for Phase 4.

## 3.4 The one-sentence ICP (write it down before marketing)

> **Solo developers and small teams (2–20) who maintain 5–50 repositories across GitHub plus at least one other forge, who know Git but don't want to memorize recovery commands, and currently stitch together `git`, `gh`, a GUI client and browser tabs.**

This is nameable, findable, and has a painful workaround. "All developers" is not a target; it is the eventual result of the phases below.

---

# PART 4 — Phased roadmap

Each phase has a **goal**, **build list**, and **exit criteria**. Do not start the next phase until the exit criteria pass.

## Phase 0 — Trust & Foundation (Weeks 1–4)
**Goal:** make what exists today reliable, legal, installable and honestly documented.

**Build**
- Add `LICENSE` (recommend **MIT** — consistent with the dependency policy that denies GPL/AGPL; if you want copyleft, choose GPL-3 and update `dependency-review.yml`).
- Single source of truth for version: `__init__.py` only. Remove hardcoded `3.47.0`, `3.81.0`, `3.82.0` from `scripts/*.py`, `packaging/installer.iss`, CI assertion; add a test that fails on drift.
- Fix concrete bugs: import `webbrowser`; persist `last_repo`; persist theme via `ThemePreferences`; fix `_toggle_theme()` label refresh.
- Remove the GitHub-auth gate from Local Git in `app.py`; make Local Git the default landing view; update window title to the real version.
- Add `.gitignore`, untrack generated `.pyc`, `egg-info`, test-output logs.
- Re-run architecture/security/packaging gates; fix the two broad exception handlers (or declare a narrow, documented policy and update the gate + README claim).
- Add `conftest.py`; include `local_git_gui.py` and domains in coverage; raise the gate only after tests are real.
- Convert the most important source-text tests into behavioral tests using `tests/git_fixture.py`: stage→commit→push, hunk staging, recovery branch, reflog restore, policy decisions.
- Add macOS to the CI matrix (3.11–3.13) and produce a `.pkg`/Homebrew cask path.
- Reconcile docs: keep one current `README.md`, mark old guides as historical, archive or update `ARCHITECTURE.md` and `ROADMAP.md`, write a single `USER_GUIDE.md` from the running app.

**Exit criteria:** clean CI on Windows/Linux/macOS; license present; zero stale version literals; all gates pass from a fresh run; a new user can install and make a first commit in under 5 minutes.

---

## Phase 1 — First Success & Product Focus (Weeks 5–8)
**Goal:** make the first five minutes magical and define the metric you will optimize.

**Build**
- Onboarding wizard: pick workspace root → auto-discover Git repos → run health checks → show "Ready / Needs attention" cards. *Shipped as a local-only, re-openable wizard in the unified shell.*
- Portfolio dashboard: repo cards with branch, dirty state, ahead/behind, PRs needing review, CI status — from local Git + GitHub. *Home now renders a local-first portfolio; forge columns are loaded only on request and never presented as zero when unloaded.*
- One guided "happy path": **Select files → Preview → Commit → Push**, with safety confirmation and visible result. This is the activation event. *Shell workflow shipped; activation counter still open.*
- Palette upgrades: fuzzy search, recents, favorites, per-command help text, keyboard-only flow. *Shipped in the unified shell.*
- Local-only activation counters (opt-in, never uploaded) or simply a documented manual research method; decide and disclose. **Decision:** ship no telemetry or counters; use manual research and opt-in interviews. The portfolio cache is local UI state, not an activation metric.
- Rewrite README as a landing page: one-line description, animated GIF, install commands (pipx/winget/brew/scoop), 60-second quickstart, "What it does not do", license, contributing, good-first-issue labels, GitHub topics (`git`, `github`, `developer-tools`, `gui`, `python`, `tui`, `git-workflow`, `mcp`, `git-gui`), social preview image.
- Recruit 10–50 design partners from recommendation threads with one-to-one messages.

**Exit criteria:** an outsider reaches first success alone in <10 minutes; activation event defined and measured; 10 active design partners; Show HN draft written but **not yet posted**.

---

## Phase 2 — Provider Abstraction & Multi-Forge (Weeks 9–16)
**Goal:** make GitHub one of many providers without rewriting the UI.

**Build**
- `ForgeProvider` protocol: `authenticate`, `list_repos`, `get_repo`, `list_prs`, `create_pr`, `review_pr`, `merge_pr`, `list_issues`, `create_issue`, `list_workflows`, `dispatch_workflow`, `list_alerts`, `web_url`, `capabilities`.
- Adapters, in priority order: **GitHub** (migrate existing REST + `gh` behind it), **GitLab** (cloud + self-managed), **Gitea/Forgejo/Codeberg**, **Bitbucket Cloud + Data Center**, **Azure DevOps**, **GitHub Enterprise**. Then community: Sourcehut, Gerrit, Radicle.
- Per-provider accounts in OS keyring; OAuth device flow where available, PAT fallback; self-hosted base URL per connection; per-repo approval before any forge call (GitComet pattern).
- Capability negotiation: palette hides unsupported commands and offers "Connect X" instead of crashing.
- Unified cross-forge PR/MR queue with review/approve/merge/comment.
- Provider conformance test suite with recorded fixtures; no network in unit tests.
- Third-party providers via Python entry points (see Part 5).

**Exit criteria:** the same PR-review flow passes against GitHub, GitLab and self-hosted Gitea in tests; no hardcoded `api.github.com` outside the GitHub adapter; docs list supported forges and required token scopes.

---

## Phase 3 — Workspaces & Fleet Operations (Weeks 17–24)
**Goal:** own "I work across many repos."

**Build**
- Upgrade workspace profiles → named workspaces with groups, tags, nested roots, import/export as a Git-tracked file.
- Fleet commands with parallel jobs and a results table: `status`, `fetch`, `pull` (ff-only, skip dirty/divergent), `push`, `checkout -b`, `exec`, `grep`.
- Worktree-first task workspaces: create an isolated workspace per task across all repos and generate a `.code-workspace` file (hike/orchardist pattern).
- Cross-repo tracked-file search; aggregate dependency/security alerts across forges.
- Saved recipes/runbooks exportable as CI workflow YAML.
- Safety unchanged: dry-run by default, never touch dirty or divergent worktrees, visible per-repo reasons.

**Exit criteria:** a synthetic 50-repo workspace reports status in <10s and safely syncs in <30s; zero destructive defaults; tested on all three OSes.

---

## Phase 4 — Agent-Aware Development & MCP (Weeks 25–32)
**Goal:** own the fastest-growing 2026 gap.

**Build**
- Detect agent config: `AGENTS.md`, `CLAUDE.md`, `.claude/`, `.github/copilot-instructions.md`, `.cursorrules`, `aider.conf.yml`; mark repos "agent-enabled".
- Agent session panel: local agent processes/sessions (Claude Code, Copilot CLI, Cursor, Gemini CLI, Aider) with working/idle/waiting state via hooks or local log watching — **local only**.
- Agent attribution: parse `Co-authored-by:` / `Generated-by:` trailers; show agent-authored %, files touched, review state per repo and PR.
- Agent PR queue: PRs with agent first drafts, stacked-PR chains, "needs human review" badge.
- Local prompt/recipe library per repo; launch an agent with selected repo/PR context.
- **MCP server mode** (`gcc serve --mcp`): expose the existing `GitService`/`JobService`/readiness/policy layer as MCP tools. Start read-only; write tools require explicit approval; full audit log of agent-invoked actions.
- Reference design: orchardist's session dashboard, GitHub MCP Server's toolset gating, Entire's commit-context idea.

**Exit criteria:** MCP server passes basic tool conformance with two different MCP hosts; session panel works with at least two agents; no credentials or prompt content leave the machine without explicit user action.

---

## Phase 5 — Surfaces & Ecosystem (Weeks 33–40)
**Goal:** meet developers where they already are; build distribution loops.

**Build**
- CLI companion `gcc`: `gcc status|sync|pr|doctor|where` — same engine, no duplicate logic. Package with pipx, winget, Scoop, Homebrew.
- TUI dashboard for terminal users (stdlib `curses` for zero deps, or optional `textual`).
- VS Code extension: open repo in GCC, show PR queue, run GCC recipes from command palette; JetBrains plugin after.
- Plugin marketplace: signed manifests, publisher verification, install-from-URL, permission scopes, sandbox/allowlist, rating and search (build on `plugin_security.py`).
- Local-only web dashboard (optional) for sharing a workspace view on a team display.
- `gh gcc` extension packaging for discovery in the GitHub CLI ecosystem.
- Public plugin SDK docs and two reference plugins (one forge adapter, one tool adapter).

**Exit criteria:** `pipx install gcc` works on all three OSes; one third-party plugin published; VS Code extension listed; CLI and GUI share >90% of core code.

---

## Phase 6 — Team, Trust & Scale (Months 10–18)
**Goal:** convert bottom-up adoption into a sustainable business without betraying the free local core.

**Build**
- Team workspaces shared as Git-tracked config (default), optional end-to-end-encrypted cloud sync (paid).
- Local audit log + optional central audit; SSO/RBAC for enterprise.
- Policy-as-code for CI/CD: enforce commit/review rules, block PRs, produce compliance reports (paid).
- Support contracts with SLA and indemnification; priority fixes.
- Governance: CODE_OF_CONDUCT, refreshed SECURITY.md, published threat model, quarterly dependency audits, public changelog and roadmap status.
- Revenue: GitHub Sponsors + Polar for sponsorware early features; team plan ~$19–49/seat/month; enterprise contract $5k–50k/yr. **Never** cripple local functionality or gate basic commands.

**Exit criteria:** 2–3 paying teams, documented support SLA, monthly release cadence, visible public roadmap with shipped items.

---

## 4.1 Phase dependency map

```
Phase 0 (trust/foundation)
   ↓
Phase 1 (first success + ICP) ──→ marketing launch (Show HN / DevHunt)
   ↓
Phase 2 (providers) ──→ Phase 3 (fleet ops)
   ↓
Phase 4 (agents + MCP) ──→ Phase 5 (CLI/TUI/IDE/plugins)
   ↓
Phase 6 (team/enterprise/revenue)
```

Phases 2 and 3 can overlap if you have help. Phase 4 should wait for Phase 2 so agent PRs work across forges. Phase 5 should wait for Phase 0's clean architecture so surfaces share one engine.

---

# PART 5 — Extension architecture: other Git tools and online apps

The user requirement — "add other git tools and apps online along with github" — should be implemented as **three extension axes** plus a **capability system**, not as hardcoded buttons.

## 5.1 Three axes

| Axis | Interface | Examples |
|---|---|---|
| **Forge adapters** | `ForgeProvider` | GitHub, GitHub Enterprise, GitLab, Gitea, Forgejo, Codeberg, Bitbucket, Azure DevOps, Sourcehut, Gerrit, Radicle |
| **VCS/tool adapters** | `ToolProvider` | `git`, Jujutsu (`jj`), Mercurial, `gh`, `glab`, `forge`, `bbt`, `ruff`, `bandit`, `pytest`, `docker`, `kubectl` |
| **App launchers** | `AppLauncher` | VS Code, Cursor, JetBrains, Sublime Merge, terminal, browser, Slack/Linear/Jira deep links |

## 5.2 Proposed layout

```
github_command_center/
├── providers/                  # new
│   ├── base.py                 # ForgeProvider, ToolProvider, AppLauncher protocols
│   ├── registry.py             # discovery via importlib.metadata entry points
│   ├── capabilities.py         # Capability enum + requirement declarations
│   ├── github/                 # migrated REST client + gh adapter
│   ├── gitlab/
│   ├── gitea/                  # covers Forgejo + Codeberg
│   ├── bitbucket/
│   ├── azure_devops/
│   └── community/              # thin entry-point stubs for third parties
├── apps/                       # new: IDE/terminal/web launchers, issue-trackers
└── services/
    ├── plugin_security.py      # existing — reuse
    └── credential_service.py   # new: OS keyring, per-provider, per-repo approval
```

## 5.3 Interface sketch (contract, not final code)

```python
class ForgeProvider(Protocol):
    name: str                      # "gitlab"
    display_name: str              # "GitLab Self-Managed"
    base_url: str                  # configurable for self-hosted

    def capabilities(self) -> set[Capability]: ...
    def authenticate(self, token: str) -> User: ...
    def list_repos(self, namespace: str | None = None) -> list[RemoteRepo]: ...
    def list_prs(self, repo: RemoteRepo, state: str = "open") -> list[PullRequest]: ...
    def create_pr(self, repo: RemoteRepo, spec: PRSpec) -> PullRequest: ...
    def review_pr(self, pr: PullRequest, decision: ReviewDecision) -> None: ...
    def merge_pr(self, pr: PullRequest, strategy: MergeStrategy) -> None: ...
    def list_issues(self, repo: RemoteRepo) -> list[Issue]: ...
    def list_workflows(self, repo: RemoteRepo) -> list[Workflow]: ...
    def dispatch_workflow(self, wf: Workflow, inputs: dict) -> Run: ...
    def web_url(self, obj: RemoteObject) -> str: ...

class ToolProvider(Protocol):
    name: str
    def is_available(self) -> bool: ...       # preflight: executable on PATH
    def capabilities(self) -> set[Capability]: ...
    def run(self, args: list[str], cwd: Path) -> CommandResult: ...
    def parse(self, raw: str) -> object: ...  # structured output for UI
```

## 5.4 Registration and safety rules

- **Discovery:** `importlib.metadata.entry_points(group="gccc.providers")` plus built-ins; no central edit needed to add a provider.
- **Manifests:** extend the existing plugin manifest with `capabilities`, `permissions`, `executables`, `min_gcc_version`, `signature` — reuse `plugin_security.py` and `PluginTrustStore`.
- **Capability-driven UI:** every palette command declares required capabilities. The palette shows only satisfied commands; for the rest, show "Connect GitLab" or "Install `jj`" as the action. This keeps 193+ commands scalable.
- **Credential isolation:** one credential per provider per account, stored in OS keyring; never in `config.json`; per-repo approval before a forge call; redact tokens from logs.
- **Dry-run default:** any new adapter's mutating command must support preview before execution (mirror the existing safety-policy pattern).
- **Capability conformance tests:** each adapter runs the same contract suite against recorded fixtures; a provider cannot ship without passing.
- **Offline-first:** all local Git/UIs work with zero providers connected; connecting a forge only enriches.

## 5.5 Adding a new provider — concrete example

To add GitLab Self-Managed:
1. Create `providers/gitlab/__init__.py` implementing `ForgeProvider` using `urllib` (no new runtime deps) with `base_url` from settings.
2. Declare capabilities: `REPOS, PRS, ISSUES, WORKFLOWS, ALERTS, REVIEW, MERGE`.
3. Add token scope requirements to `SECURITY.md` and the connection form.
4. Add `tests/providers/test_gitlab_contract.py` using the shared conformance suite + mocked responses.
5. Register the built-in in `registry.py` (or ship as an entry-point plugin).
6. No UI changes: the palette, PR queue and workspace cards pick it up automatically.

---

# PART 6 — Marketing plan

## 6.1 Positioning message house

- **Headline:** "One cockpit for every repository, every forge, every agent."
- **Subhead:** "Local-first Git command center. Deep recovery, multi-forge PRs, agent-aware review. Free, open source, no account."
- **Three proof points:** (1) reflog/dangling-object recovery with safety branches; (2) one PR queue across GitHub, GitLab, Gitea…; (3) no telemetry, OS keyring, signed plugins.
- **Honest contrast:** "If you only ever use GitHub Desktop-style commits, this is more than you need. If you've ever lost a commit, this is for you."

## 6.2 Channel ladder — do them in this order

1. **README + docs (years of shelf life).** Repo is the landing page. GIF above the fold, install commands, quickstart, limitations, license, contributing, topics. GitHub is a search engine — optimize for it.
2. **Integration listings (long shelf life).** `gh-extension` topic, PyPI, winget, Scoop, Homebrew, Chocolatey, awesome-git lists, `git-scm.com/tools/guis` PR, AlternativeTo, StackShare, SaaSHub, DevHunt.
3. **One technical write-up per month (long shelf life).** e.g. "Designing safety policies for a Git GUI: how to make recovery branches automatic", "Zero-runtime-dependency desktop Git in Python", "What 193 palette commands taught us about progressive disclosure."
4. **Answer recommendation threads (medium shelf life).** r/git, r/programming, r/devops, r/webdev, Hacker News "what GUI do you use?" threads, GitHub Discussions. Answer the question first, disclose you built it, name where it falls short. Be a member before a promoter; never paste the same pitch.
5. **Show HN (one-time spike).** After Phase 1, with a working no-signup demo. Title: "Show HN: GCC – a local-first Git GUI with reflog recovery and one command palette." Stay in the thread all day; never ask for upvotes.
6. **Product Hunt / DevHunt (one-day spike).** Same morning as Show HN, visual demo, maker comment like the HN body. Convert the spike with a great README.
7. **Newsletters & community (compounding).** TLDR, Console.dev, Python Weekly, Cooper Press, DEV Community, Bluesky/X demo GIFs, Discord/GitHub Discussions, monthly changelog.

## 6.3 Launch sequence

- **Pre-launch (Phase 0–1):** 10–50 design partners from one-to-one outreach; capture their exact wording for the ICP sentence; decide bottom-up self-serve (recommended) vs founder-led sales.
- **Soft launch (end of Phase 1):** Show HN + DevHunt + Product Hunt same week; answer every issue within hours; publish the changelog.
- **Forge launch (end of Phase 2):** "GitHub is now just one provider" technical post; target GitLab/Gitea communities specifically.
- **Agent launch (end of Phase 4):** MCP + agent-session demo; target Claude Code/Copilot/Cursor communities; submit to MCP registries.
- **Ecosystem launch (Phase 5):** plugin marketplace CLI extension; invite third-party provider PRs.

## 6.4 Metrics that matter

| Metric | Why |
|---|---|
| **Activation** — first successful commit+push via GUI within 10 min | North star |
| Weekly active repositories / workspaces | Real recurring usage |
| Providers connected per active user | Validates multi-forge thesis |
| 7- and 30-day retention | Whether the wedge is sticky |
| Plugin installs and third-party provider count | Ecosystem health |
| Paid conversions / sponsor tiers | Business viability, tracked separately |

GitHub stars measure awareness only — never optimize for them alone.

## 6.5 Monetization (Phase 6, not before)

- **Free forever:** all local Git, recovery, workspace, palette, plugin, MCP read tools, CLI, TUI. No account. No telemetry.
- **Paid team plan (~$19–49/seat/month):** shared encrypted config, audit log, CI policy enforcement, priority support.
- **Enterprise ($5k–50k/yr):** SSO/RBAC, SLA, indemnification, custom provider development.
- **Sponsors/Polar/Sponsorware:** early access to new surfaces for 30–60 days, then open source.
- **Never:** paywall core Git commands, require an account for local repos, or add telemetry by default. That destroys the trust USP.

---

# PART 7 — Risks & mitigations

| Risk | Mitigation |
|---|---|
| Tkinter feels dated vs Electron/native Rust apps | Double down on zero-dependency speed and keyboard flow; ship optional TUI/CLI; invest in theming/accessibility already started |
| GitKraken/BranchBay add agent features first | Move Phase 4 earlier if signals accelerate; the MCP surface is a fast-follow with existing services |
| Provider API churn breaks adapters | Conformance suite + capability negotiation + pinned API versions + monthly CI contract runs |
| Feature bloat makes UI unusable | Capability-driven palette with recents/favorites; guided workflows over raw command lists; user research on first success |
| Security incident from plugins/agents | Reuse trust store, permission scopes, executable allowlist, dry-run default, audit log, per-repo approval, published threat model |
| Bus factor / maintenance | MIT license + CONTRIBUTING + good-first-issues + architecture gates + documentation; sponsor funding |
| Stale docs/gates erode trust | Phase 0 makes docs and gates part of CI, not manual artifacts |
| "For all developers" dilutes message | Use the named ICP until Phase 5; expand audience phase by phase |

---

# PART 8 — Immediate next 30 days

1. **Decide the brand question:** keep "GitHub Command Center" with the tagline "GitHub is one provider, not the product", or rename to **"Git Command Center (GCC)"** with GitHub as the flagship adapter. Recommendation: rename the product, keep the repo URL for SEO continuity.
2. **Add `LICENSE`** (MIT recommended) — this alone unblocks adoption.
3. **Fix Phase 0 bugs and version drift** (`webbrowser`, `last_repo`, theme, auth gate, hardcoded versions).
4. **Untrack generated artifacts** and refresh gates from a clean checkout.
5. **Write the new README** with GIF + install + quickstart + limitations, and set GitHub topics.
6. **Recruit 10 design partners** with one-to-one messages referencing something they actually did; capture their words.
7. **Build the `ForgeProvider` protocol skeleton** and add GitLab as the second adapter behind a feature flag — this is the single highest-leverage architectural move and validates the whole thesis early.

---

## Appendix A — What "best tool for all developers" requires, honestly

- **Beginners:** a 60-second path from install to first push, plain-language confirmations, and an undo/recovery safety net. (Phases 0–1, already partially present.)
- **Power users:** graph, hunk staging, worktrees, reflog, object surgery, scriptable CLI. (Present today; sharpen in Phases 1/5.)
- **Multi-repo developers:** fleet status/sync/exec and workspace profiles. (Phase 3.)
- **Cross-forge developers:** provider adapters, self-hosted support, unified PR queue. (Phase 2.)
- **Agent-first developers:** session visibility, attribution, MCP tools, stacked PR review. (Phase 4.)
- **Teams/enterprises:** shared config, audit, policy enforcement, SSO, support. (Phase 6.)

GCC already covers a surprising amount of the expert end of that spectrum. The roadmap is about making it *reliable*, *discoverable*, *extensible*, and *expandable* — not about starting over.

## Appendix B — Research sources consulted

- GitHub Octoverse 2026 (commits, agent-authored PRs, stacked PRs, Copilot trends)
- JetBrains Developer Ecosystem Report 2026 (hosting shares, Git/IDE/terminal usage)
- DevHunt State of Dev Tools 2026 (launch categories, pricing, MCP/agent growth)
- Vendor pages and 2026 comparisons: GitKraken, Tower, Sublime Merge, GitHub Desktop, Sourcetree, BranchBay, Gitorii, GitPort, GitComet
- OSS project docs: orchardist, atlas, metarepo, soko, hrd, multi-repo, hike, orbito, github-overview, gh-pr-dashboard, gh-launchpad
- Go-to-market and monetization guides for developer tools (2026), GitHub MCP Server and MCP git server documentation
