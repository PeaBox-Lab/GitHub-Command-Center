from __future__ import annotations

import json
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib

from version_info import project_version

ROOT = Path(__file__).resolve().parents[1]
VERSION = project_version()
py = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
init = (ROOT / "github_command_center/__init__.py").read_text(encoding="utf-8")
fail = []
checks = {
    "pyproject_dynamic_version": py["project"].get("dynamic") == ["version"],
    "setuptools_version_attr": py["tool"]["setuptools"]["dynamic"]["version"]["attr"] == "github_command_center.__version__",
    "package_version": f'__version__ = "{VERSION}"' in init,
    "console_entry_point": py["project"]["scripts"].get("github-command-center") == "github_command_center.app:main",
    "coverage_gate": py["tool"]["coverage"]["report"]["fail_under"] >= 70,
    "architecture_gate": (ROOT / "scripts/architecture_gate.py").exists(),
    "security_gate": (ROOT / "scripts/security_gate.py").exists(),
    "packaging_gate": (ROOT / "scripts/packaging_gate.py").exists(),
    "ci": (ROOT / ".github/workflows/ci.yml").exists(),
    "codeql": (ROOT / ".github/workflows/codeql.yml").exists(),
    "dependency_review": (ROOT / ".github/workflows/dependency-review.yml").exists(),
    "release_security": (ROOT / ".github/workflows/release-security.yml").exists(),
}
for key, value in checks.items():
    if not value:
        fail.append(key)
report = {"version": VERSION, "checks": checks, "passed": not fail, "failures": fail}
(ROOT / "release-readiness.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print(json.dumps(report, indent=2))
raise SystemExit(bool(fail))
