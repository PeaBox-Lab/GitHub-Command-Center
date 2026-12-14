# 07 — Roadmap & Final Status

## Done
- Revamp R1–R6 (v3.108.0–v3.113.0): single navigation, scrollbars/overflow,
  one 199-command catalog, per-view polish, accessibility/token wiring,
  release hardening.
- GUI verification fixes (v3.114.0), collapsible Forge queues (v3.115.0),
  Forge state preservation (v3.116.0), bottom-pinned Changes composer
  (v3.117.0) — all screenshot-verified at default and minimum sizes.
- Guideline adoption A1–A4 (v3.118.0): `.sdlc/` artifacts, in-repo smoke
  harnesses, `docs/USER_GUIDE.md`, `.env.example`, repo-wide Ruff ratchet,
  scoped mypy (core layers clean), requirements retro-fit + validation.

## Pending / deferred (in-repo)
- History async loading; `cli.py` parser/report split; Forge view split
  behind `build()`; SBOM generated from wheel; domains migration off the
  injection namespace (then F401/F821 ignores can be removed); UI mypy
  burn-down (81 errors); Docker/xvfb hang localization (P5);
  Changes composer is done — remaining R4 note is History async only.

## Known limitations
- Local Docker GUI validation hangs post-install (2 runs, terminated);
  CI xvfb job is the Linux GUI gate.
- Forge writes (comment/close/merge), secrets/variables, raw `gh api`
  intentionally CLI-only pending dry-run/confirmation design.
- Legacy generations retained deliberately (Gen-0 behind
  `GCC_LEGACY_UI=1`, domains behind Classic parity).

## Owner-gated (needs maintainer accounts/credentials)
- Push + tag; verify CI incl. new xvfb GUI + mypy jobs.
- PyPI Trusted Publishing → `pipx install github-command-center`.
- Windows Authenticode signing; macOS packaging + notarization.
- winget / Scoop / Homebrew submissions (`scripts/generate_package_manifests.py`).

## Future roadmap (prioritized)
1. Short-term: push/tag + CI green (incl. xvfb/mypy), PyPI listing.
2. Medium: domains injection migration + UI mypy burn-down; History async;
   `cli.py`/Forge splits; signed installers and registry listings.
3. Long-term: team policy surfaces and sustainable revenue per
   `PRODUCT_STRATEGY.md` Phase 6 — only on explicit request.
