# Architecture

GitHub Command Center (GCC) is a local-first Python/Tkinter application.
The authoritative version is `__version__` in
`github_command_center/__init__.py`; every gate derives it from there.

## Layout

```text
github_command_center/
├── __init__.py        # single-source __version__
├── app.py             # entry dispatcher (modern shell; GCC_LEGACY_UI=1 → legacy)
├── cli.py             # gccc — headless reports over shared services
├── tui.py             # gccc-tui — stdlib-only terminal dashboard (uses cli.build_report)
├── local_git_gui.py   # compatibility namespace for legacy centres/domains
├── core/              # error boundary (HANDLED_EXCEPTIONS), command gateway
├── models/            # typed CommandResult / RepositoryState
├── services/          # Tk-free business logic (Git, jobs, portfolio, agents, MCP audit...)
├── providers/         # ForgeProvider contract + GitHub/GitLab/Gitea/Azure/Bitbucket adapters
├── mcp/               # local stdio MCP server (read-only + approval-gated writes)
├── centers/           # extracted specialist windows (Gen-1)
├── features/domains/  # legacy specialist classes (Gen-2, palette parity retained)
└── ui/
    ├── shell.py       # unified shell: rail navigation, header, status, event loop
    ├── styles.py      # theme palettes + platform font tokens (ui_font/FONT_MONO)
    ├── command_registry.py  # 199-command catalog (modern + Classic)
    ├── command_palette.py   # Ctrl+K palette
    └── views/         # seven lazy views: home, changes, history, branches, sync, forge, tools
```

## Four UI generations (retained deliberately)

1. **Gen 0** — legacy GitHub-first app (`app.py`, only with `GCC_LEGACY_UI=1`).
2. **Gen 1** — extracted `centers/` windows on `GitService`/`JobService`.
3. **Gen 2** — `features/domains/` classes reached through the legacy palette
   and, since revamp R3, also through the modern registry's Classic category.
   `local_git_gui.py` injects centre/domain symbols into domain modules;
   treat that namespace as frozen during migration.
4. **Gen 3** — the modern shell (`ui/shell.py` + `ui/views/`), default entry.

CLI, TUI and MCP share `services/`; the TUI delegates to `cli.build_report`
so safety rules live in exactly one place.

## Invariants

1. Local Git works fully offline. No account, telemetry or background
   network call is ever required to navigate or use local features.
2. **No provider/forge call during view render.** Forge panels load only on
   an explicit button press, through `shell.run_provider_call`
   (background thread → queued event → `_poll_events` dispatch).
3. Git execution goes through `GitService`/the command gateway with argv
   arrays — never `shell=True`. Mutating fleet/task/editor/plugin flows are
   dry-run first; `sync --apply` is the only CLI path that contacts a remote.
4. Credentials stay in each forge CLI's own store; GCC stores only
   non-secret context (hosts, projects) in `~/.gccc-*.json`.
5. Views preserve user state across refresh: discovery completion rebuilds
   only views that opt in (`refreshes_on_discovery`, Home only), and
   Changes/History/Branches keep typed/selected state.
6. Every theme surface reads the active palette from `ui/styles.py`;
   fonts come from `ui_font`/`FONT_MONO` tokens (platform families,
   global font scale). No hard-coded font families in new code.
7. Background work uses the shell's `_run_background` helper
   (thread → `_events` queue → `_poll_events`); never block the Tk thread
   on subprocess or network.
8. Seven-view navigation is stable (`⌂ Home … ⌘ Tools`); new tools enter
   through the registry/palette, not new nav views.

## Gates

`scripts/architecture_gate.py`, `security_gate.py`,
`release_readiness_gate.py` and `packaging_gate.py` must pass for every
release; CI additionally runs ruff, bandit, pip-audit and coverage.
`scripts/architecture_gate.py` budgets refer to `local_git_gui.py`
("shell_lines" in its report), not `ui/shell.py`.

See `REVAMP_PLAN.md` for the revamp sequence that produced the current
structure and `PRODUCT_STRATEGY.md` for product roadmap and positioning.
