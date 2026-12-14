# 01 — Concept & Architecture (retro-fit)

Derived from `PRODUCT_STRATEGY.md`, `ARCHITECTURE.md` and `REVAMP_PLAN.md`;
this file is the SDLC handoff view, those remain canonical.

## Concept
Local-first command center for Git: daily commits through reflog recovery,
multi-forge review through each forge's own CLI, and AI-agent work
visibility — no account, no telemetry, no subscription. Wedge: the
intersection of local-first + deep Git safety/recovery + multi-forge +
agent-aware, which no current tool fully owns.

## Architecture (summary)
- **Services layer (Tk-free):** GitService, JobService, portfolio, fleet,
  task workspaces, agent scan/attribution/sessions, prompt library, plugin
  catalog/trust, prefs, MCP audit. Single git boundary via
  `core/command_gateway.py`; typed errors via `core/error_boundary.py`.
- **Providers:** `ForgeProvider` protocol (GitHub via `gh`, GitLab,
  GitHub Enterprise, Gitea/Forgejo/Codeberg, Azure DevOps, Bitbucket);
  normalized rows; capability-gated UI; credentials stay in CLI stores.
- **Surfaces:** unified Tk shell (7 views, lazy), `gccc` CLI and `gccc-tui`
  over shared `build_report` builders, `gccc-mcp` stdio JSON-RPC with
  read-only tools always on and approval-token-gated writes.
- **Legacy generations retained:** Gen-0 app (`GCC_LEGACY_UI=1`), extracted
  `centers/`, and `features/domains/` (141 classes) reachable via the
  modern registry's Classic category since R3.
- **Invariants:** offline local Git; no provider call during render;
  dry-run-first mutations; argv-only subprocess; version single-sourced in
  `github_command_center/__init__.py`.

## Risks / constraints
Tk threading (main-thread blocking mitigated by the queued event loop +
`_run_background`); legacy injection namespace in `local_git_gui.py`
(frozen during migration); headless CI GUI tests need xvfb; Windows/macOS
packaging needs owner-held signing credentials.
