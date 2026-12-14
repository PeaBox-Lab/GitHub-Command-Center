# GitHub Command Center 3.113.0 Release Notes

Revamp Iteration 6 release.

## What was reviewed
The QA audit's release-path findings: `release-security.yml` hard-coded artifact names per version (breaking on every bump), claimed bandit/ruff/pip-audit via workflow-text matching without executing them, and ran the packaging gate after `python -m build` — the gate empties `dist/`, deleting the wheel/sdist before attestation and upload. The architecture audit flagged eleven duplicated thread+event runners in `ui/shell.py`, the deferred domains font sweep, and the stale v3.42 `ARCHITECTURE.md`.

## Changes
- **Release workflow**: version resolved from `__version__` into step outputs and used for checksum verification, attestation subject and artifact paths; ruff, bandit and pip-audit now run as real steps; the packaging gate runs before the wheel build so its output directory cleanup cannot destroy build artifacts. The CI quality job was reordered to match.
- **Shell async collapse**: provider calls, fleet operations, task workspaces, forge alerts, agent scan/analysis/session reads and MCP-audit reads now share `_run_background` (one thread + queue delivery path, identical `(callback, result)` payloads — `run_git` keeps its distinct payload because the poll loop treats git completions specially).
- **Domains font sweep**: all 18 legacy domain modules migrated to `ui_font`/`FONT_MONO` tokens, completing the sweep across shell, views, dialogs, centres and domains.
- **Architecture doc**: `ARCHITECTURE.md` rewritten — four UI generations, layering and entry points, the no-render-time-provider-call invariant, async/event rules, font token rule, and the gate's `shell_lines` naming trap.
- No feature was removed or changed semantically; no account, telemetry or provider call during render was added.
- **Docker status**: a bounded rerun (`python -u`, `pytest-timeout --timeout=60`, modern/nav subset under xvfb) was started with this release; the previous unbounded run hung without output and was terminated. The CI xvfb job remains the reliable Linux GUI gate.

## Deliberately deferred
Owner-gated items: pushing/tagging, PyPI publication, Windows code signing and macOS notarization/packaging, winget/Scoop/Homebrew submissions. In-repo follow-ups: `cli.py` parser/report split, Forge view split behind its facade, spacing-scale refactor, duplicate navigation-model modules.

## Compatibility
All v3.71-v3.112 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No provider call happens while a view renders.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.113.0.
