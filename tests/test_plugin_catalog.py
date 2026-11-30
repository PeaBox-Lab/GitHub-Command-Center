"""Offline plugin catalog: discover, assess and copy manifests without running them."""

from __future__ import annotations

import ast
import json
from pathlib import Path

from github_command_center.services.plugin_catalog import PluginCatalogService
from github_command_center.services.plugin_trust import PluginTrustStore

ROOT = Path(__file__).parents[1]


def _manifest(plugin_id: str = "com.example.local", **updates: object) -> dict:
    value = {
        "manifest_version": 1,
        "id": plugin_id,
        "name": "Example local tool",
        "version": "1.2.3",
        "publisher": "Example Labs",
        "description": "A reviewed local helper",
        "command": ["python", "-m", "pytest", "-q"],
        "permissions": ["process.execute", "filesystem.read"],
    }
    value.update(updates)
    return value


def _service(tmp_path: Path, *, plugins: list[dict] | None = None, roots: list[Path] | None = None) -> PluginCatalogService:
    catalog = tmp_path / "catalog.json"
    if plugins is not None:
        catalog.write_text(json.dumps({"plugins": plugins}), encoding="utf-8")
    return PluginCatalogService(catalog_path=catalog, trust_path=tmp_path / "trust.json", roots=roots or [])


def test_bundled_catalog_is_local_searchable_and_filterable(tmp_path):
    service = _service(tmp_path)
    report = service.list_entries()
    assert report.summary.startswith("3 plugin(s)")
    assert all(entry.allowed for entry in report.entries)
    assert {entry.source for entry in report.entries} == {"built-in"}

    forge = service.list_entries(query="forge")
    assert [entry.plugin_id for entry in forge.entries] == ["com.githubcc.forge-pr-list"]

    git_plugin = service.list_entries(permission="git.read", allowed_only=True)
    assert [entry.plugin_id for entry in git_plugin.entries] == ["com.githubcc.git-status"]


def test_user_catalog_respects_explicit_trust_and_signature_policy(tmp_path):
    service = _service(tmp_path, plugins=[_manifest(), _manifest("com.example.blocked", command=["powershell", "x"])])
    entries = {entry.plugin_id: entry for entry in service.list_entries().entries}
    assert entries["com.example.local"].allowed is True
    assert entries["com.example.local"].trusted is False
    assert entries["com.example.blocked"].allowed is False
    assert any("Executable is not allowlisted" in error for error in entries["com.example.blocked"].errors)

    PluginTrustStore(tmp_path / "trust.json").save(["Example Labs"])
    trusted = service.get("com.example.local")
    assert trusted is not None and trusted.trusted is True

    PluginTrustStore(tmp_path / "trust.json").save(["Example Labs"], require_signature=True)
    signed_policy = service.get("com.example.local")
    assert signed_policy is not None and signed_policy.allowed is False
    assert any("signature" in error.lower() for error in signed_policy.errors)


def test_project_catalogs_are_discovered_from_workspace_roots(tmp_path):
    project = tmp_path / "workspace" / "demo"
    folder = project / ".git" / "gccc-plugins"
    folder.mkdir(parents=True)
    (folder / "local.json").write_text(json.dumps(_manifest()), encoding="utf-8")
    report = _service(tmp_path, roots=[tmp_path / "workspace"]).list_entries()
    project_entry = next(entry for entry in report.entries if entry.source == "project")
    assert project_entry.plugin_id == "com.example.local"
    assert str(project_entry.path).endswith("local.json")


def test_invalid_catalog_is_reported_as_blocked_instead_of_hidden(tmp_path):
    (tmp_path / "catalog.json").write_text("{ not json", encoding="utf-8")
    report = PluginCatalogService(catalog_path=tmp_path / "catalog.json", trust_path=tmp_path / "trust.json").list_entries()
    invalid = next(entry for entry in report.entries if entry.source == "user")
    assert invalid.allowed is False
    assert any("could not be read" in error.lower() for error in invalid.errors)


def test_install_plan_dry_run_then_apply_copies_only_a_manifest(tmp_path):
    repo = tmp_path / "demo"
    (repo / ".git").mkdir(parents=True)
    service = _service(tmp_path)
    entry = service.get("com.githubcc.git-status")
    assert entry is not None

    plan = service.install_plan(entry, repo)
    assert plan.allowed is True
    assert plan.action == "install"
    assert plan.destination == str(repo / ".git" / "gccc-plugins" / "com.githubcc.git-status.json")
    assert not Path(plan.destination).exists()

    result = service.install(plan)
    assert result.ok is True
    installed = json.loads(Path(plan.destination).read_text(encoding="utf-8"))
    assert installed["id"] == "com.githubcc.git-status"
    assert installed["enabled"] is True

    repeat = service.install_plan(entry, repo)
    assert repeat.action == "replace" and repeat.allowed is False
    assert any("already exists" in error for error in repeat.errors)
    assert service.install_plan(entry, repo, replace=True).allowed is True


def test_blocked_install_is_refused_without_writing(tmp_path):
    repo = tmp_path / "demo"
    (repo / ".git").mkdir(parents=True)
    service = _service(tmp_path, plugins=[_manifest("com.example.blocked", command=["powershell", "x"])])
    entry = service.get("com.example.blocked")
    assert entry is not None

    plan = service.install_plan(entry, repo)
    assert plan.allowed is False
    assert "Blocked:" in plan.reason
    result = service.install(plan)
    assert result.ok is False and result.action == "blocked"
    assert not Path(plan.destination).exists()


def test_catalog_service_has_no_process_or_network_surface():
    tree = ast.parse((ROOT / "github_command_center" / "services" / "plugin_catalog.py").read_text(encoding="utf-8"))
    imports = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.add(node.module.split(".")[0])
    assert not {"subprocess", "requests", "urllib", "socket", "webbrowser"} & imports
