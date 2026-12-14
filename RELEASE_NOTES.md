# GitHub Command Center 3.118.0 Release Notes

SDLC guidelines adoption release.

## What was reviewed
The project was mapped against `AGENTS_GUIDELINES.MD` (multi-agent SDLC orchestration): scope-locked artifacts under `.sdlc/`, an 8-agent flow with QA/test/validation gates, strict typing and lint cleanliness, zero dead code, lean dependencies, and a structured final report. Most product code already complied; the gaps were process artifacts, repo-wide lint debt, absent type checking, and harnesses living outside the workspace.

## Changes
- **`.sdlc/` handoff artifacts**: live task board (seeded from the revamp plan through R7/A tasks), concept & architecture, requirements & stories (FR/NFR + Given/When/Then), implementation notes, QA code review, test report, validation traceability matrix, and roadmap & final status.
- **In-repo harnesses & docs**: smoke scripts moved to `scripts/smoke_cli.py` and `scripts/smoke_tui.py` (workspace-relative paths), user guide consolidated at `docs/USER_GUIDE.md` (README, installer, PyInstaller spec, build script, PyPI URL and tests updated), and `.env.example` documents the supported environment variables.
- **Ruff ratchet**: 349 unused imports removed; lazy-loader false positives refactored to `importlib`; documented per-file baselines for legacy one-liner style and the `local_git_gui` injection namespace — `ruff check github_command_center tests scripts` now passes repo-wide. (Lesson recorded in `.sdlc/04`: never blanket `--fix` the injection hub.)
- **mypy adoption**: scoped to `core/`, `models/`, `providers/`, `services/` — 51 files, zero errors, enforced in CI. Fixes it surfaced: plugin-catalog fallback missing the required `command` field, a latent `NameError` in the legacy app's async failure lambda (deleted `exc`), Bitbucket/Azure `self.repository` shadowing the protocol method (renamed), and protocol defaults for capability-gated Forge methods. UI/cli/tui burn-down (81 errors) is tracked in `.sdlc/04-qa-code-review.md`.
- No feature was removed; no account, telemetry or provider call during render was added.

## Deliberately deferred
Owner-gated: push/tag, PyPI publication, code signing/notarization, registry submissions. In-repo: domains injection migration (then F401/F821 exemptions can be removed), UI mypy burn-down, History async loading, `cli.py`/Forge splits, SBOM-from-wheel, Docker/xvfb hang localization.

## Compatibility
All v3.71-v3.117 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No provider call happens while a view renders.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.118.0.
