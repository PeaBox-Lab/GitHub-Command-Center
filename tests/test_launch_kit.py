"""Launch kit: macOS CI, package manifests and community files stay honest."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "generate_package_manifests.py"


def _load_generator():
    spec = importlib.util.spec_from_file_location("generate_package_manifests", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_manifests_render_version_and_checksum():
    generator = _load_generator()
    digest = "a" * 64
    manifests = generator.build_manifests("3.105.0", sha256=digest)
    assert set(manifests) == {
        "scoop/github-command-center.json",
        "homebrew/github-command-center.rb",
        "winget/GitHub.CommandCenter.yaml",
    }
    scoop = json.loads(manifests["scoop/github-command-center.json"])
    assert scoop["version"] == "3.105.0"
    assert scoop["hash"] == digest
    assert "v3.105.0" in manifests["homebrew/github-command-center.rb"]
    assert digest in manifests["homebrew/github-command-center.rb"]
    winget = manifests["winget/GitHub.CommandCenter.yaml"]
    assert "PackageVersion: 3.105.0" in winget
    assert digest in winget


def test_manifests_without_checksum_are_explicit_templates():
    generator = _load_generator()
    manifests = generator.build_manifests("3.105.0")
    assert all("REPLACE_WITH_RELEASE_SHA256" in text for text in manifests.values())


def test_manifest_checksum_must_be_hex():
    generator = _load_generator()
    with pytest.raises(ValueError, match="64 hexadecimal"):
        generator.build_manifests("3.105.0", sha256="not-a-hash")


def test_generator_writes_manifests(tmp_path):
    generator = _load_generator()
    written = generator.write_manifests(
        tmp_path, generator.build_manifests("3.105.0", sha256="b" * 64)
    )
    assert len(written) == 3
    assert all(path.is_file() for path in written)


def test_macos_ci_and_community_files_exist():
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "macos-latest" in ci
    assert (ROOT / "CODE_OF_CONDUCT.md").is_file()
    assert (ROOT / ".github" / "ISSUE_TEMPLATE" / "bug_report.md").is_file()
    assert (ROOT / ".github" / "ISSUE_TEMPLATE" / "feature_request.md").is_file()
    assert (ROOT / ".github" / "PULL_REQUEST_TEMPLATE.md").is_file()
    assert (ROOT / "packaging" / "README.md").is_file()


def test_readme_is_a_landing_page():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "Local-first. Forge-agnostic. Agent-aware." in readme
    assert "pipx install github-command-center" in readme
    assert "What it does not do" in readme
    assert "generate_package_manifests.py" in readme


def test_pyproject_declares_pypi_metadata():
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert 'license = "MIT"' in text
    assert "setuptools>=77" in text
    assert 'Homepage = "https://github.com/PeaBox-Lab/GitHub-Command-Center"' in text
    assert "Operating System :: MacOS" in text
    assert "Programming Language :: Python :: 3.13" in text
    assert '"git"' in text and '"mcp"' in text


def test_console_entry_points_are_callable():
    from github_command_center import app, cli, tui
    from github_command_center.mcp import cli as mcp_cli

    assert callable(app.main)
    assert callable(cli.main)
    assert callable(tui.main)
    assert callable(mcp_cli.main)
