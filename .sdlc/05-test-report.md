# 05 — Test Report

**Verdict: PASS** (2026-12-14, v3.118.0 adoption run)

## Commands executed (exact)
- `ruff check github_command_center tests scripts` → PASS (after F401 cleanup of 349 imports + documented per-file ratchet in `pyproject.toml`; initial blanket fix broke `local_git_gui` injection imports — restored, exempted with justification, regression-tested via legacy palette tests)
- `python -m mypy` (scoped `[tool.mypy]` files) → PASS, 51 files, 0 errors. UI/cli/tui scope measured separately: 81 errors / 13 files (burn-down)
- `python -c "...pytest.main(['-q'])"` with `gc.disable()` → **530 passed, 1 skipped, 230 subtests passed**
- `python scripts/architecture_gate.py`, `security_gate.py`, `release_readiness_gate.py`, `packaging_gate.py` → all PASS at 3.118.0
- `python -X utf8 scripts/smoke_cli.py` → all checks true (version 3.118.0)
- `python -X utf8 scripts/smoke_tui.py` → all checks true
- Screenshot verification (diagnostic harness, all 7 views × default/minimum sizes): PASS, no exceptions — see `docs/screenshots/` for the committed set

## Failures found & fixed during this run
1. `test_v371_productivity.test_palette_routes` — F401 cleanup had removed injection-hub imports from `local_git_gui.py`; restored + exempted.
2. mypy surfaced: plugin-catalog fallback missing required `command`; legacy app async `exc` capture (deleted name); Bitbucket/Azure `self.repository` shadowing the protocol method. All fixed with tests passing.

## Not covered / known gaps
- Docker/xvfb local GUI runs hang post-install (2 runs terminated); CI xvfb job is the Linux GUI gate (P5).
- macOS GUI tests run only the non-GUI subset in CI.
- Legacy `features/domains` remain outside coverage/mypy scope (ratcheted, tracked in 04/07).
