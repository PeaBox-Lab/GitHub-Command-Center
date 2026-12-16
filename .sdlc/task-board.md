# Task Board — GitHub Command Center

Live status maintained by the Task Orchestrator (see AGENTS_GUIDELINES §2).
Seeded from `REVAMP_PLAN.md` and `PRODUCT_STRATEGY.md` on adoption (v3.118.0).

| ID | Task | Owner | Status | Evidence |
|---|---|---|---|---|
| R1 | Shell declutter: single navigation, contrast tokens, scrollbar crash fix | Developer | DONE | v3.108.0, `docs/screenshots/` |
| R2 | Scrollbars everywhere + wrapping action rows | Developer | DONE | v3.109.0 |
| R3 | One catalog: 146 Classic specs + singleton launches | Developer | DONE | v3.110.0, `tests/test_classic_catalog.py` |
| R4 | Per-view polish (Home tools, Changes states, History preserve, Forge Return) | Developer | DONE | v3.111.0 |
| R5 | Accessibility wiring, font tokens, test fixtures, repo hygiene | Developer | DONE | v3.112.0 |
| R6 | Release hardening: dynamic version, real lint/security steps, async collapse | Developer | DONE | v3.113.0 |
| R7 | GUI verification fixes (header overflow, Home scroll, Tools/Changes clipping) | Developer | DONE | v3.114.0, diag captures |
| R8 | Collapsible Forge queues | Developer | DONE | v3.115.0 |
| R9 | Forge row/input preservation across refresh | Developer | DONE | v3.116.0 |
| R10 | Changes composer pinned at bottom (Text-height root cause) | Developer | DONE | v3.117.0 |
| A1 | Adopt AGENTS_GUIDELINES: `.sdlc/` scaffold, in-repo harnesses, `.env.example`, guide relocation | Orchestrator | DONE | v3.118.0, `.sdlc/task-board.md` |
| A2 | Ruff ratchet: repo-wide F401 fix + legacy per-file baseline, CI enforces | QA Reviewer | DONE | `.sdlc/04-qa-code-review.md` (ruff clean repo-wide) |
| A3 | mypy scoped adoption (services/providers/ui) + burn-down list | Developer | DONE (scoped) | v3.124.0: 95 files clean incl. `mcp/` and legacy `app.py`; centers/domains burn-down tracked in `04` |
| A4 | Requirements retro-fit + validation matrix (Stories → MET/PARTIAL) | Validator | DONE | `.sdlc/02-*.md`, `.sdlc/06-*.md` |
| P1 | Push + tag v3.118.0, verify CI (incl. xvfb GUI job) | Owner | BLOCKED (owner action) | — |
| P2 | PyPI publication via Trusted Publishing; pipx listing | Owner | BLOCKED (owner action) | `packaging/README.md` |
| P3 | Code signing (Windows Authenticode, macOS notarization) | Owner | BLOCKED (owner action) | certificates/credentials |
| P4 | winget / Scoop / Homebrew submissions (manifests generated) | Developer after P1–P3 | TODO | `scripts/generate_package_manifests.py` |
| P5 | Docker/xvfb local hang localization (CI xvfb job is the gate) | Test Engineer | TODO | `.sdlc/07-roadmap-and-final-status.md` |
| P6 | History async loading (done v3.119.0); `cli.py` split (done v3.120.0); Forge view split (done v3.121.0); SBOM from wheel (done v3.121.0) | Developer | DONE | `REVAMP_PLAN.md` R6 notes |

Rules: one owner per file at a time; only one agent installs packages or
binds ports at once; destructive actions need explicit user approval;
a blocker failing 3 rework cycles escalates to the user.
