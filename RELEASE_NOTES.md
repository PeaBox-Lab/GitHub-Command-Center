# GitHub Command Center 3.112.0 Release Notes

Revamp Iteration 5 release.

## What was reviewed
The accessibility and hygiene findings from the audits: the shell read only `theme_mode` while `font_scale`/`large_text`/`high_contrast` preferences existed unused; the Accessibility centre wrote `reduce_motion` while preferences defined `reduced_motion`, so the setting silently did not round-trip; rail hints were hover-only; dialog/centre surfaces still hard-coded fonts; and the repository tracked 163 `.pyc` files plus egg-info/test-output junk and three centre modules shadowed by same-named packages.

## Changes
- **Accessibility wired shell-wide**: `ui_font` honors a global clamped font scale (`set_font_scale`, 0.85–1.75). The shell applies `font_scale`, `large_text` (≥1.25) and `high_contrast` at startup via `_apply_accessibility_prefs`, and the Accessibility centre now writes the correct `reduced_motion` key plus `font_scale`, then asks the shell to re-apply live.
- **Keyboard hints**: rail buttons show their plain-English hint on `FocusIn` as well as hover.
- **Font sweep completed** for UI dialogs and centres (32 files): hard-coded Segoe UI/Consolas literals replaced with `ui_font`/`FONT_MONO`. The legacy `features/domains` generation is deferred to the R6 migration.
- **Test fixtures**: `tests/conftest.py` provides a shared withdrawn `gcc_app` fixture and a `wait_until` polling helper for new tests.
- **Repo hygiene**: deleted the shadowed `centers/branches.py`, `centers/recovery.py` and `centers/releases.py` (their packages define supersets; verified by import), and untracked 172 junk files (`.pyc`, egg-info, test outputs). Filenames are already covered by `.gitignore` (plus `/summary2.txt`).
- No feature was removed; no account, telemetry or provider call during render was added.

## Deliberately deferred
Spacing-scale and width-driven wraplength refactor, duplicate navigation-model modules, `ARCHITECTURE.md` rewrite, domains font sweep, release-workflow hardening and shell async-boilerplate collapse (R6) per `REVAMP_PLAN.md`.

## Compatibility
All v3.71-v3.111 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No provider call happens while a view renders.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.112.0.
