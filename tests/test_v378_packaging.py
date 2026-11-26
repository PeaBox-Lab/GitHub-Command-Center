try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib
from pathlib import Path

ROOT = Path(__file__).parents[1]


def test_package_metadata():
    p = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert p["project"]["dynamic"] == ["version"]
    assert p["tool"]["setuptools"]["dynamic"]["version"]["attr"] == "github_command_center.__version__"
    assert p["project"]["requires-python"] == ">=3.10"
    assert p["project"]["scripts"]["github-command-center"] == "github_command_center.app:main"


def test_build_system():
    p = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert p["build-system"]["build-backend"] == "setuptools.build_meta"


def test_packaging_gate_has_self_inclusion_protection():
    s = (ROOT / "scripts/packaging_gate.py").read_text(encoding="utf-8")
    assert "if rel.name.startswith(NAME)" in s
    assert "any(n.startswith('dist/')" in s


def test_coverage_is_scoped_and_gated():
    p = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert p["tool"]["coverage"]["report"]["fail_under"] == 70
    assert "github_command_center/features/domains/*" in p["tool"]["coverage"]["run"]["omit"]
