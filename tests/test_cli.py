"""Headless CLI: local inventory, safe plans, previews and shared services."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from xml.etree import ElementTree as ET

import pytest

from github_command_center import cli, cli_reports
from github_command_center.services.agent_attribution_service import AgentAttribution, AttributionReport
from github_command_center.services.agent_config_service import AgentConfigService, AgentRepoReport, AgentScanReport
from github_command_center.services.agent_session_service import AgentSession, AgentSessionReport
from github_command_center.services.fleet_operations_service import FleetReport, FleetResult
from github_command_center.services.mcp_audit_service import McpAuditService
from github_command_center.services.preferences_service import PreferencesService
from github_command_center.services.task_workspace_service import (
    TaskRepoPlan,
    TaskWorkspacePlan,
    TaskWorkspaceReport,
    TaskWorkspaceResult,
)
from github_command_center.services.workspace_discovery import RepositoryInfo


def _preferences(tmp_path: Path, roots: list[Path]) -> str:
    workspace = tmp_path / "prefs.json"
    PreferencesService(workspace).save({"workspace_roots": [str(root) for root in roots], "onboarding_complete": True})
    return str(workspace)


def _repo(tmp_path: Path, name: str = "demo", **changes) -> RepositoryInfo:
    values = {
        "name": name,
        "branch": "main",
        "changed": 0,
        "ahead": 0,
        "behind": 0,
        "upstream": "origin/main",
        "valid": True,
    }
    values.update(changes)
    return RepositoryInfo(path=tmp_path / name, **values)


def _run(capsys, argv: list[str]) -> tuple[int, str, str]:
    code = cli.main(argv)
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def test_parser_exposes_local_first_commands():
    parser = cli.build_parser()
    argv = {
        "status": ["status"],
        "where": ["where"],
        "doctor": ["doctor"],
        "grep": ["grep", "needle"],
        "sync": ["sync", "fetch"],
        "task": ["task", "ship", "--task-root", "."],
        "agents": ["agents", "scan"],
        "prompts": ["prompts", "list"],
        "plugins": ["plugins", "list"],
        "editor": ["editor", "vscode", "--target", "."],
        "audit": ["audit"],
    }
    for command, values in argv.items():
        assert parser.parse_args(values).command == command
    assert parser.parse_args(["status", "--json"]).json is True
    assert parser.parse_args(["sync", "fetch"]).apply is False
    assert parser.parse_args(["sync", "fetch", "--apply"]).apply is True
    assert parser.parse_args(["agents", "attribute", "--limit", "10"]).limit == 10
    with pytest.raises(SystemExit):
        parser.parse_args(["sync", "checkout"])


def test_status_and_where_report_workspace_inventory(tmp_path, capsys, monkeypatch):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    prefs = _preferences(tmp_path, [workspace])
    monkeypatch.setattr(cli_reports, "discover_repositories", lambda _roots, **_kwargs: [_repo(workspace, changed=1)])

    code, out, err = _run(capsys, ["status", "--json", "--preferences", prefs])
    assert code == 0 and err == ""
    payload = json.loads(out)
    assert payload["roots"] == [str(workspace)]
    assert payload["summary"]["dirty"] == 1
    assert payload["repositories"][0]["health"] == "Uncommitted work"

    code, out, _err = _run(capsys, ["status", "--preferences", prefs])
    assert code == 0
    assert "demo" in out and "Uncommitted work" in out

    code, out, _err = _run(capsys, ["where", "--json", "--preferences", prefs])
    assert code == 0
    payload = json.loads(out)
    assert payload["roots"][0]["exists"] is True
    assert payload["repositories"][0]["name"] == "demo"


def test_doctor_checks_git_and_reports_warnings(tmp_path, capsys, monkeypatch):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    prefs = _preferences(tmp_path, [workspace])
    monkeypatch.setattr(cli_reports, "discover_repositories", lambda _roots, **_kwargs: [])
    monkeypatch.setattr(cli_reports.shutil, "which", lambda _name: "C:/git/bin/git.exe")
    calls = []

    def fake_run(argv, **kwargs):
        calls.append((argv, kwargs))
        return SimpleNamespace(returncode=0, stdout="git version 2.50.0", stderr="")

    monkeypatch.setattr(cli_reports.subprocess, "run", fake_run)

    code, out, _err = _run(capsys, ["doctor", "--json", "--preferences", prefs])
    assert code == 0
    payload = json.loads(out)
    assert payload["ok"] is True
    assert payload["checks"][0]["detail"] == "git version 2.50.0"
    assert [check["name"] for check in payload["checks"]] == [
        "Git available",
        "Workspace roots",
        "Repositories discovered",
        "Working tree health",
        "Agent readiness",
        "MCP audit log",
    ]
    assert calls[0][0] == ["git", "--version"]

    code, out, _err = _run(capsys, ["doctor", "--preferences", prefs])
    assert code == 0 and "warning(s)" in out


def test_doctor_fails_when_git_is_missing(tmp_path, capsys, monkeypatch):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    monkeypatch.setattr(cli_reports, "discover_repositories", lambda _roots, **_kwargs: [])
    monkeypatch.setattr(cli_reports.shutil, "which", lambda _name: None)
    code, out, _err = _run(capsys, ["doctor", "--json", "--preferences", _preferences(tmp_path, [workspace])])
    assert code == 1
    assert json.loads(out)["ok"] is False


def test_grep_uses_fleet_service_without_a_dry_run_flag(tmp_path, capsys, monkeypatch):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    repo = _repo(workspace)
    prefs = _preferences(tmp_path, [workspace])
    monkeypatch.setattr(cli_reports, "discover_repositories", lambda _roots, **_kwargs: [repo])
    calls = []

    class FakeFleet:
        def run(self, operation, repositories, **kwargs):
            calls.append((operation, list(repositories), kwargs))
            return FleetReport(
                operation=operation,
                results=[FleetResult(path=str(repo.path), name=repo.name, operation=operation, action="run", output="README.md:1:needle")],
            )

    monkeypatch.setattr(cli_reports, "FleetOperationsService", FakeFleet)
    code, out, _err = _run(capsys, ["grep", "needle", "--json", "--preferences", prefs])
    assert code == 0
    payload = json.loads(out)
    assert payload["search"] == "needle"
    assert "README.md:1:needle" in payload["results"][0]["output"]
    assert calls[0][0] == "grep"
    assert calls[0][2].get("dry_run") is False


def test_sync_is_dry_run_until_apply(tmp_path, capsys, monkeypatch):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    repo = _repo(workspace)
    prefs = _preferences(tmp_path, [workspace])
    monkeypatch.setattr(cli_reports, "discover_repositories", lambda _roots, **_kwargs: [repo])
    calls = []

    class FakeFleet:
        def run(self, operation, repositories, **kwargs):
            calls.append((operation, kwargs.get("dry_run")))
            return FleetReport(
                operation=operation,
                dry_run=bool(kwargs.get("dry_run", True)),
                results=[FleetResult(path=str(repo.path), name=repo.name, operation=operation, action="planned", reason="Planned: safe to run")],
            )

    monkeypatch.setattr(cli_reports, "FleetOperationsService", FakeFleet)
    code, out, _err = _run(capsys, ["sync", "pull", "--json", "--preferences", prefs])
    assert code == 0
    payload = json.loads(out)
    assert payload["mode"] == "DRY RUN" and payload["dry_run"] is True
    assert calls[-1] == ("pull", True)

    code, out, _err = _run(capsys, ["sync", "push", "--apply", "--json", "--preferences", prefs])
    assert code == 0
    payload = json.loads(out)
    assert payload["mode"] == "APPLY" and payload["dry_run"] is False
    assert calls[-1] == ("push", False)

    code, out, _err = _run(capsys, ["sync", "fetch", "--preferences", prefs])
    assert code == 0 and "--apply" in out


def test_task_plans_then_applies_only_with_explicit_flag(tmp_path, capsys, monkeypatch):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    parent = tmp_path / "worktrees"
    parent.mkdir()
    repo = _repo(workspace)
    prefs = _preferences(tmp_path, [workspace])
    monkeypatch.setattr(cli_reports, "discover_repositories", lambda _roots, **_kwargs: [repo])
    calls = []

    class FakeTasks:
        def plan(self, repositories, task, root, **kwargs):
            calls.append(("plan", task, root, kwargs))
            return TaskWorkspacePlan(
                task=task,
                slug="ship-cli",
                root=root,
                branch_prefix=kwargs.get("branch_prefix", "task/"),
                base=kwargs.get("base", "HEAD"),
                workspace_file=str(Path(root) / "ship-cli" / "ship-cli.code-workspace"),
                repositories=[
                    TaskRepoPlan(source=str(repo.path), target=str(Path(root) / "ship-cli" / repo.name), branch="task/ship-cli", name=repo.name)
                ],
            )

        def create(self, plan):
            calls.append(("create", plan.slug))
            return TaskWorkspaceReport(
                task=plan.task,
                slug=plan.slug,
                root=plan.root,
                workspace_file=plan.workspace_file,
                results=[
                    TaskWorkspaceResult(
                        source=plan.repositories[0].source,
                        target=plan.repositories[0].target,
                        branch=plan.repositories[0].branch,
                        name=repo.name,
                        action="created",
                        reason="Worktree created",
                    )
                ],
            )

    monkeypatch.setattr(cli_reports, "TaskWorkspaceService", FakeTasks)
    argv = ["task", "Ship CLI", "--task-root", str(parent), "--json", "--preferences", prefs]
    code, out, _err = _run(capsys, argv)
    assert code == 0
    payload = json.loads(out)
    assert payload["mode"] == "dry-run" and payload["slug"] == "ship-cli"
    assert calls[-1][0] == "plan"

    code, out, _err = _run(capsys, argv + ["--apply"])
    assert code == 0
    payload = json.loads(out)
    assert payload["mode"] == "apply" and payload["summary"]["created"] == 1
    assert calls[-1] == ("create", "ship-cli")


def test_agents_commands_reuse_local_services(tmp_path, capsys, monkeypatch):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    repo = _repo(workspace)
    prefs = _preferences(tmp_path, [workspace])
    monkeypatch.setattr(cli_reports, "discover_repositories", lambda _roots, **_kwargs: [repo])

    scan = AgentScanReport(repositories=[AgentRepoReport(repo=str(repo.path), name=repo.name, enabled=True, agents=["codex"])])
    monkeypatch.setattr(cli_reports, "AgentConfigService", lambda: SimpleNamespace(scan_all=lambda _repos: scan))
    code, out, _err = _run(capsys, ["agents", "scan", "--json", "--preferences", prefs])
    assert code == 0 and json.loads(out)["repositories"][0]["agents"] == ["codex"]

    attribution = AttributionReport(
        repositories=[AgentAttribution(repo=str(repo.path), name=repo.name, total_commits=4, agent_commits=1, percent=25.0, agents=["codex"])]
    )
    monkeypatch.setattr(cli_reports, "AgentAttributionService", lambda: SimpleNamespace(analyze_all=lambda _repos: attribution))
    code, out, _err = _run(capsys, ["agents", "attribute", "--json", "--preferences", prefs])
    assert code == 0 and json.loads(out)["repositories"][0]["agent_commits"] == 1

    session = AgentSession(
        agent="codex",
        session="abc",
        repo=repo.name,
        title="Review CLI",
        last_activity="today",
        events=3,
        source="Codex logs",
        path=str(tmp_path / "session.jsonl"),
    )
    sessions = AgentSessionReport(sessions=[session])
    monkeypatch.setattr(cli_reports, "AgentSessionService", lambda **_kwargs: SimpleNamespace(scan_all=lambda _repos: sessions))
    code, out, _err = _run(capsys, ["agents", "sessions", "--json", "--preferences", prefs])
    assert code == 0 and json.loads(out)["sessions"][0]["agent"] == "codex"


def test_prompts_preview_renders_placeholders_without_launching(tmp_path, capsys):
    prompts_file = tmp_path / "prompts.json"
    prompts_file.write_text(
        json.dumps(
            {
                "prompts": [
                    {
                        "name": "Review changes",
                        "agent": "codex",
                        "prompt": "Review {{repo}} at {{branch}} for {{task}}",
                        "description": "Local review prompt",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    code, out, err = _run(
        capsys,
        [
            "prompts",
            "list",
            "--json",
            "--prompts-file",
            str(prompts_file),
            "--repo",
            "C:/src/demo",
            "--branch",
            "main",
            "--task",
            "ship CLI",
        ],
    )
    assert code == 0 and err == ""
    payload = json.loads(out)
    row = payload["prompts"][0]
    assert row["prompt"] == "Review C:/src/demo at main for ship CLI"
    assert row["command"] == ["codex", "exec", row["prompt"]]
    assert "no agent was launched" in payload["summary"]


def test_plugins_list_verify_and_install_are_dry_run_until_apply(tmp_path, capsys):
    repo = tmp_path / "demo"
    (repo / ".git").mkdir(parents=True)
    catalog = tmp_path / "catalog.json"
    catalog.write_text(
        json.dumps(
            {
                "plugins": [
                    {
                        "manifest_version": 1,
                        "id": "com.example.local",
                        "name": "Example local tool",
                        "version": "1.2.3",
                        "publisher": "Example Labs",
                        "description": "Reviewed local helper",
                        "command": ["python", "-m", "pytest", "-q"],
                        "permissions": ["process.execute", "filesystem.read"],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    common = ["--catalog", str(catalog)]

    code, out, _err = _run(capsys, ["plugins", "list", "--json", "--query", "example", *common])
    assert code == 0 and json.loads(out)["entries"][0]["plugin_id"] == "com.example.local"

    code, out, _err = _run(capsys, ["plugins", "verify", "com.example.local", "--json", *common])
    assert code == 0 and json.loads(out)["allowed"] is True

    install = ["plugins", "install", "com.example.local", "--target", str(repo), "--json", *common]
    destination = repo / ".git" / "gccc-plugins" / "com.example.local.json"
    code, out, _err = _run(capsys, install)
    assert code == 0
    assert json.loads(out)["mode"] == "dry-run" and not destination.exists()

    code, out, _err = _run(capsys, install + ["--apply"])
    assert code == 0
    assert json.loads(out)["mode"] == "apply" and destination.exists()


def test_plugin_install_exposes_verification_and_replace_flags():
    args = cli.build_parser().parse_args(
        [
            "plugins", "install", "com.example.local", "--target", "/repo",
            "--key", "publisher.key", "--package", "plugin.py",
            "--keys-file", "keys.json", "--replace", "--apply",
        ]
    )
    assert args.plugin_key == "publisher.key"
    assert args.plugin_package == "plugin.py"
    assert args.plugin_keys_file == "keys.json"
    assert args.plugin_replace is True and args.apply is True


def test_plugin_catalog_reuses_install_verification_flags(monkeypatch):
    args = cli.build_parser().parse_args(
        [
            "plugins", "install", "com.example.local", "--target", "/repo",
            "--key", "publisher.key", "--package", "plugin.py", "--keys-file", "keys.json",
        ]
    )
    captured: dict = {}
    monkeypatch.setattr(cli_reports, "PluginCatalogService", lambda **kwargs: captured.update(kwargs))

    cli_reports._plugin_catalog(args, {})

    assert captured["verification_key"] == "publisher.key"
    assert captured["package"] == "plugin.py"
    assert captured["keyring_path"] == "keys.json"


def test_plugin_install_passes_explicit_replace_to_the_plan(tmp_path, capsys, monkeypatch):
    calls: dict = {}
    entry = SimpleNamespace(plugin_id="demo", name="Demo", to_dict=lambda: {"plugin_id": "demo"})
    plan = SimpleNamespace(
        allowed=True,
        action="replace",
        destination="installed.json",
        reason="Reviewed local manifest",
        errors=(),
        to_dict=lambda: {"action": "replace"},
    )
    result = SimpleNamespace(
        ok=True,
        destination="installed.json",
        reason="Installed reviewed local manifest",
        to_dict=lambda: {"ok": True},
    )
    service = SimpleNamespace(
        get=lambda _plugin_id: entry,
        install_plan=lambda _entry, _target, *, replace: (
            calls.update(replace=replace) or plan
        ),
        install=lambda _plan: result,
    )
    monkeypatch.setattr(cli_reports, "_plugin_catalog", lambda _args, _prefs: (service, "catalog", "keys"))

    code, out, _err = _run(
        capsys,
        ["plugins", "install", "demo", "--target", str(tmp_path), "--replace", "--apply", "--json"],
    )

    assert code == 0 and json.loads(out)["mode"] == "apply"
    assert calls["replace"] is True


def test_editor_plans_then_applies_reviewed_tasks_and_blocks_jsonc(tmp_path, capsys):
    repo = tmp_path / "demo"
    (repo / ".git").mkdir(parents=True)
    destination = repo / ".vscode" / "tasks.json"
    argv = ["editor", "vscode", "--target", str(repo), "--json"]

    code, out, err = _run(capsys, argv)
    assert code == 0 and err == ""
    payload = json.loads(out)
    assert payload["mode"] == "dry-run" and payload["action"] == "create"
    assert payload["allowed"] is True and not destination.exists()
    assert all(task["command"] == "gccc" for task in payload["tasks"])

    code, out, _err = _run(capsys, [*argv, "--apply"])
    assert code == 0
    payload = json.loads(out)
    assert payload["mode"] == "apply" and payload["ok"] is True and destination.exists()
    assert json.loads(destination.read_text(encoding="utf-8"))["tasks"][0]["label"] == "GCC: Status"

    code, out, _err = _run(capsys, ["editor", "cursor", "--target", str(repo)])
    assert code == 0 and "cursor tasks" in out and "unchanged" in out

    destination.write_text('{\n  // JSONC comments are refused\n  "tasks": [],\n}\n', encoding="utf-8")
    before = destination.read_text(encoding="utf-8")
    code, out, _err = _run(capsys, [*argv, "--apply"])
    assert code == 1
    assert json.loads(out)["action"] == "blocked"
    assert destination.read_text(encoding="utf-8") == before


def test_editor_jetbrains_plans_and_applies_reviewed_run_configurations(tmp_path, capsys):
    repo = tmp_path / "jetbrains-demo"
    (repo / ".git").mkdir(parents=True)
    destination = repo / ".idea" / "runConfigurations"
    argv = ["editor", "jetbrains", "--target", str(repo), "--json"]

    code, out, err = _run(capsys, argv)
    assert code == 0 and err == ""
    payload = json.loads(out)
    assert payload["mode"] == "dry-run" and payload["action"] == "create"
    assert len(payload["files"]) == 7 and not destination.exists()

    code, out, _err = _run(capsys, [*argv, "--apply"])
    assert code == 0 and json.loads(out)["ok"] is True
    status = destination / "GCC_Status.xml"
    assert status.is_file()
    configuration = ET.parse(status).getroot().find("configuration")
    assert configuration is not None and configuration.get("name") == "GCC: Status"

    code, out, _err = _run(capsys, ["editor", "jetbrains", "--target", str(repo)])
    assert code == 0 and "jetbrains tasks" in out and "unchanged" in out


def test_audit_reads_sanitized_local_log(tmp_path, capsys):
    service = McpAuditService(tmp_path / "audit.jsonl")
    service.record(
        tool="gccc_fleet_grep",
        arguments={"pattern": "needle", "api_key": "supersecretvalue"},
        outcome="ok",
        approval="not_required",
        error="",
        duration_ms=4,
        client="Codex",
    )
    log = str(service.path)
    code, out, _err = _run(capsys, ["audit", "--json", "--audit-log", log])
    assert code == 0
    payload = json.loads(out)
    assert payload["total"] == 1
    assert payload["entries"][0]["arguments"]["api_key"] == "[redacted]"
    assert "supersecretvalue" not in out

    code, out, _err = _run(capsys, ["audit", "--audit-log", log])
    assert code == 0 and "gccc_fleet_grep" in out


def test_app_main_dispatches_cli_surface(tmp_path, capsys, monkeypatch):
    from github_command_center.app import main

    workspace = tmp_path / "workspace"
    workspace.mkdir()
    prefs = _preferences(tmp_path, [workspace])
    monkeypatch.setattr(cli_reports, "discover_repositories", lambda _roots, **_kwargs: [_repo(workspace)])
    with pytest.raises(SystemExit) as exited:
        main(["status", "--json", "--preferences", prefs])
    assert exited.value.code == 0
    assert json.loads(capsys.readouterr().out)["summary"]["repositories"] == 1


def test_cli_reports_service_errors_without_a_traceback(tmp_path, capsys, monkeypatch):
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    def broken(_roots, **_kwargs):
        raise OSError("workspace is unavailable")

    monkeypatch.setattr(cli_reports, "discover_repositories", broken)
    code, out, err = _run(capsys, ["status", "--preferences", _preferences(tmp_path, [workspace])])
    assert code == 2 and out == ""
    assert "gccc: workspace is unavailable" in err


def test_agent_config_service_still_scans_real_repositories(tmp_path):
    workspace = tmp_path / "workspace" / "demo"
    (workspace / ".git").mkdir(parents=True)
    (workspace / "AGENTS.md").write_text("# Agent rules\n", encoding="utf-8")
    report = AgentConfigService().scan(workspace, "demo")
    assert report.enabled is True
    assert "Agents" in report.agents
