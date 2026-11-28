"""MCP tool surface backed by GCC's local services."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from github_command_center import __version__
from github_command_center.mcp.cli import build_parser
from github_command_center.mcp.tools import ToolContext, build_tools
from github_command_center.mcp.protocol import McpServer
from github_command_center.services.fleet_operations_service import FleetReport, FleetResult
from github_command_center.services.task_workspace_service import TaskWorkspacePlan, TaskWorkspaceReport


READ_TOOLS = (
    "gccc_list_repositories",
    "gccc_repository_status",
    "gccc_recent_commits",
    "gccc_fleet_status",
    "gccc_fleet_grep",
    "gccc_fleet_plan",
    "gccc_task_workspace_plan",
    "gccc_agent_readiness",
    "gccc_agent_attribution",
    "gccc_agent_sessions",
    "gccc_prompt_list",
)
WRITE_TOOLS = ("gccc_fleet_apply", "gccc_task_workspace_create")


def _git(path, *args):
    return subprocess.run(["git", *args], cwd=path, text=True, capture_output=True, check=True)


def _repo(path, name="demo"):
    path = path / name
    path.mkdir(parents=True)
    _git(path, "init", "-q", "-b", "main")
    _git(path, "config", "user.name", "MCP Test")
    _git(path, "config", "user.email", "mcp@example.com")
    (path / "README.md").write_text("needle in the haystack\n", encoding="utf-8")
    _git(path, "add", ".")
    _git(path, "commit", "-q", "-m", "Initial commit")
    return path


def _context(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    repo = _repo(workspace)
    prefs = tmp_path / "prefs.json"
    prefs.write_text(json.dumps({"workspace_roots": [str(workspace)]}), encoding="utf-8")
    return ToolContext(preferences_path=prefs, roots=[str(workspace)]), repo, workspace


def _server(context, *, allow_writes=False):
    return McpServer(build_tools(context, allow_writes=allow_writes), token_generator=lambda: "APPROVE-1")


def _call(server, name, arguments=None, token=None, request_id=1):
    args = dict(arguments or {})
    if token:
        args["approval_token"] = token
    response = server.handle(
        {"jsonrpc": "2.0", "id": request_id, "method": "tools/call", "params": {"name": name, "arguments": args}}
    )
    assert "error" not in response, response
    result = response["result"]
    text = result["content"][0]["text"]
    try:
        return result, json.loads(text)
    except ValueError:
        return result, text


class FakeFleet:
    def __init__(self):
        self.calls = []

    def run(self, operation, repositories, **kwargs):
        self.calls.append((operation, list(repositories), kwargs))
        return FleetReport(
            operation=operation,
            dry_run=kwargs.get("dry_run", True),
            results=[FleetResult(path=str(repositories[0].path), name=repositories[0].name, operation=operation, action="planned")],
        )


def test_default_tools_are_read_only_and_deterministic(tmp_path):
    context, _, _ = _context(tmp_path)
    server = _server(context)
    tools = server.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]
    assert tuple(tool["name"] for tool in tools) == READ_TOOLS
    assert all(tool["annotations"]["readOnlyHint"] for tool in tools)
    assert all(not tool["annotations"]["openWorldHint"] for tool in tools)


def test_allow_writes_adds_approval_gated_tools(tmp_path):
    context, _, _ = _context(tmp_path)
    server = _server(context, allow_writes=True)
    tools = server.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]
    assert tuple(tool["name"] for tool in tools) == READ_TOOLS + WRITE_TOOLS
    assert all(tool["annotations"]["readOnlyHint"] is False for tool in tools[-2:])
    assert all("approval_token" in tool["inputSchema"]["properties"] for tool in tools[-2:])


def test_list_repositories_and_repository_status(tmp_path):
    context, repo, _ = _context(tmp_path)
    server = _server(context)

    _, listed = _call(server, "gccc_list_repositories")
    assert listed["count"] == 1
    assert listed["repositories"][0]["name"] == "demo"

    result, status = _call(server, "gccc_repository_status", {"path": str(repo)})
    assert "isError" not in result
    assert status["branch"] == "main"
    assert status["status_porcelain"] == []

    (repo / "scratch.txt").write_text("dirty\n", encoding="utf-8")
    _, status = _call(server, "gccc_repository_status", {"path": str(repo)})
    assert status["changed"] == 1
    assert status["status_porcelain"] == ["?? scratch.txt"]


def test_recent_commits_and_fleet_grep(tmp_path):
    context, repo, _ = _context(tmp_path)
    server = _server(context)

    result, commits = _call(server, "gccc_recent_commits", {"path": str(repo), "limit": 5})
    assert "isError" not in result
    assert "Initial commit" in commits["commits"][0]

    result, matches = _call(server, "gccc_fleet_grep", {"pattern": "needle"})
    assert "isError" not in result
    assert matches["summary"]["total"] == 1
    assert "needle" in matches["results"][0]["output"]


def test_fleet_plan_is_dry_run_and_apply_needs_approval(tmp_path):
    context, repo, _ = _context(tmp_path)
    fleet = FakeFleet()
    context.fleet = fleet
    server = _server(context, allow_writes=True)

    result, planned = _call(server, "gccc_fleet_plan", {"operation": "fetch"})
    assert "isError" not in result
    assert planned["dry_run"] is True
    assert fleet.calls[-1][2]["dry_run"] is True

    result, _ = _call(server, "gccc_fleet_apply", {"operation": "fetch"})
    assert result["isError"] is True
    assert fleet.calls[-1][2]["dry_run"] is True

    result, applied = _call(server, "gccc_fleet_apply", {"operation": "fetch"}, token="APPROVE-1")
    assert "isError" not in result
    assert applied["dry_run"] is False
    assert fleet.calls[-1][2]["dry_run"] is False


def test_invalid_tool_arguments_surface_as_tool_errors(tmp_path):
    context, _, _ = _context(tmp_path)
    server = _server(context)
    result, _ = _call(server, "gccc_repository_status", {"path": str(tmp_path / "missing")})
    assert result["isError"] is True

    result, _ = _call(server, "gccc_fleet_grep", {})
    assert result["isError"] is True


def test_task_workspace_plan_and_create(tmp_path):
    context, _, workspace = _context(tmp_path)

    class FakeTasks:
        def __init__(self):
            self.created = False

        def plan(self, repositories, task, root, **kwargs):
            return TaskWorkspacePlan(
                task=task, slug="demo-task", root=root, branch_prefix="task/", base="HEAD", workspace_file=str(Path(root) / "demo-task.code-workspace")
            )

        def create(self, plan):
            self.created = True
            return TaskWorkspaceReport(task=plan.task, slug=plan.slug, root=plan.root, dry_run=False)

    tasks = FakeTasks()
    context.task_workspaces = tasks
    server = _server(context, allow_writes=True)

    result, planned = _call(server, "gccc_task_workspace_plan", {"task": "Demo task", "root": str(workspace)})
    assert "isError" not in result
    assert planned["slug"] == "demo-task"
    assert tasks.created is False

    result, _ = _call(server, "gccc_task_workspace_create", {"task": "Demo task", "root": str(workspace)})
    assert result["isError"] is True
    assert tasks.created is False

    result, created = _call(server, "gccc_task_workspace_create", {"task": "Demo task", "root": str(workspace)}, token="APPROVE-1")
    assert "isError" not in result
    assert created["dry_run"] is False
    assert tasks.created is True


def test_agent_tools_and_prompt_list(tmp_path):
    context, repo, workspace = _context(tmp_path)
    (repo / "AGENTS.md").write_text("Be local-first.\n", encoding="utf-8")
    server = _server(context)

    result, readiness = _call(server, "gccc_agent_readiness")
    assert "isError" not in result
    assert len(readiness["repositories"]) == 1
    assert readiness["repositories"][0]["enabled"] is True
    assert "Agents" in readiness["repositories"][0]["agents"]

    result, _ = _call(server, "gccc_agent_attribution", {"limit": 5})
    assert "isError" not in result

    result, sessions = _call(server, "gccc_agent_sessions")
    assert "isError" not in result
    assert isinstance(sessions["sessions"], list)

    (tmp_path / ".gccc-agent-prompts.json").write_text(
        json.dumps(
            {
                "version": 1,
                "prompts": [
                    {
                        "id": "p1",
                        "name": "Review",
                        "prompt": "Review {repo}",
                        "agent": "codex",
                        "scope": str(repo),
                        "tags": [],
                        "created_at": "2026-11-28T00:00:00+00:00",
                        "updated_at": "2026-11-28T00:00:00+00:00",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    context.prompts.path = tmp_path / ".gccc-agent-prompts.json"
    result, prompts = _call(server, "gccc_prompt_list", {"repo": str(repo)})
    assert "isError" not in result
    assert prompts["count"] == 1


def test_cli_parser_defaults():
    parser = build_parser()
    assert parser.parse_args([]).allow_writes is False
    arguments = parser.parse_args(
        ["--allow-writes", "--root", "one", "--root", "two", "--audit-log", "audit.jsonl"]
    )
    assert arguments.roots == ["one", "two"]
    assert arguments.audit_log == "audit.jsonl"
    assert "Local-only" in parser.description


def test_app_main_dispatches_mcp_subcommand(capsys):
    from github_command_center.app import main

    with pytest.raises(SystemExit) as exited:
        main(["mcp", "--version"])
    assert exited.value.code == 0
    assert __version__ in capsys.readouterr().out
