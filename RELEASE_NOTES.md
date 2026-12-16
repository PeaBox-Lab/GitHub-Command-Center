# GitHub Command Center 3.125.0 Release Notes

Mypy ratchet release (centers layer).

## What was reviewed
\centers/\ (42 source files) reported zero errors with default mypy and zero errors with --check-untyped-defs. The only in-file errors before fixing were: \self.focus\ in \ccessibility_center.py\ shadowed \	k.Misc.focus()\, and two unannotated \dict\ literals (\	ypes={}\ and \cur={}\). All were fixed with targeted renames and type annotations.

## Changes
- **Mypy scope widened** in \[tool.mypy]\ to \github_command_center/centers\ -- 96 files, zero errors, enforced in CI.
- **\self.focus\ renamed to \self.focus_var\** in \ccessibility_center.py\: the BooleanVar assignment was shadowing \	k.Misc.focus\, causing 7 errors (method-assign, incompatible-types, missing-attribute cascades). All .set/.get calls updated; Checkbutton variable param corrected.
- **Annotated dict literals**: \	ypes: dict[str, int] = {}\ in \developer/engineering.py\; \cur: dict[str, str] = {}\ in \git_productivity/productivity.py\.
- Verified with both default and --check-untyped-defs modes across the full MCP + CLI + TUI test suites. No provider call, account or telemetry added; seven-view navigation unchanged.
- Retained all cumulative features and single-source versioning.

## Deliberately deferred
\eatures/domains/\ and \local_git_gui/\ mypy coverage (300+ errors under --check-untyped-defs, dominated by workspace productivity; these are on a separate burn-down path); Docker/xvfb hang localization (P5); owner-gated publication/signing per \.sdlc/07-roadmap-and-final-status.md\.

## Compatibility
All v3.71-v3.124 functionality and all architecture, security, readiness, packaging, checksum, manifest, and integrity gates remain retained. No provider call happens while a view renders.

## Historical compatibility
Version 3.72 introduced commit graph filters plus stash diff and conflict previews; these capabilities remain included in v3.125.0.
