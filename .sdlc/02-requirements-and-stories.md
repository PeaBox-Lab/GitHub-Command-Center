# 02 — Requirements & User Stories (retro-fit)

## Functional requirements (summary)
- FR1 Daily Git: stage (incl. hunks), commit, diff, branch/tag/stash/worktree ops, fetch/pull/push with confirmations.
- FR2 Recovery: reflog/dangling/detached-HEAD recovery planners, safety branches, typed policy assessments.
- FR3 Forge (read-only GUI): repo summary/portfolio, PR/issue detail+checks+reviews+comments, my-work, search, Actions runs/jobs, workflow definitions, caches, releases with notes/assets, PR files — all user-initiated via forge CLIs through the shared background boundary.
- FR4 Fleet: dry-run-first multi-repo status/fetch/pull/push/branch, tracked-file grep, recipes.
- FR5 Agent-aware: config detection, attribution, session logs, prompt library, MCP server + audit trail.
- FR6 Surfaces: GUI + `gccc` CLI + `gccc-tui`; offline plugin catalog with publisher verification; editor adapters (VS Code/Cursor/JetBrains), dry-run first.
- FR7 Theming/accessibility: 4 themes, platform font tokens + scale, persisted prefs.

## Non-functional requirements
- NFR1 Local-first: no account/telemetry/activation counters; local Git works fully offline.
- NFR2 Safety: no provider/network call during render; mutations dry-run + confirm; dirty/divergent worktrees skipped with reasons.
- NFR3 Performance: navigation never blocks on network (background provider calls); startup discovery off-thread.
- NFR4 Portability: Windows/Linux/macOS (CI), Python ≥3.10, stdlib-only runtime (keyring declared dependency).
- NFR5 Quality gates: architecture/security/readiness/packaging gates + ruff/bandit/pip-audit in CI; ≥500 tests.

## Key user stories (Given/When/Then)
1. *First success*: Given a fresh install, when I open GCC and pick a workspace root, then repos are discovered in the background and Home shows the next action — no sign-in.
2. *Commit safely*: Given uncommitted changes, when I stage selected files and write a message, then Commit is one primary action and my draft survives refresh until success.
3. *Recover lost work*: Given a lost commit, when I open Recovery, then reflog/dangling candidates are listed with a safe restore path (safety branch first).
4. *Review a PR*: Given a forge CLI signed in, when I press Load on a PR queue/detail, then rows load in the background with checks/reviews/comments and Open-selected/Return opens the CLI-returned URL.
5. *Fleet sync*: Given many repos, when I plan a fleet pull, then dirty/divergent repos are skipped with reasons and nothing mutates until I apply.
6. *Agent visibility*: Given agent-authored commits, when I open Agent attribution, then share/agents/files are reported locally with no network.
7. *CLI parity*: Given the same workspace, when I run `gccc status --json`, then I get the same report the GUI shows; only `sync --apply` contacts a remote.
8. *Keyboard flow*: Given the palette, when I press Ctrl+K, type, and use ↑↓/Enter/Ctrl+D, then tools launch/favorite without a mouse.
