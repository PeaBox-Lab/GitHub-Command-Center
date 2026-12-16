"""Read-first MCP tools backed by GCC's existing local services.

Every tool uses an argument-array Git boundary, refuses shell strings and never
calls a forge. Mutating tools are only registered when a human enables writes,
and the server still requires a per-call approval token before running them.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable, Iterable

from ..services.agent_attribution_service import AgentAttributionService
from ..services.agent_config_service import AgentConfigService
from ..services.agent_prompt_service import AgentPromptService
from ..services.agent_session_service import AgentSessionService
from ..services.fleet_operations_service import (
    CHECKOUT,
    FETCH,
    PULL,
    PUSH,
    STATUS,
    FleetOperationsService,
)
from ..services.git_service import GitService
from ..services.preferences_service import PreferencesService
from ..services.task_workspace_service import TaskWorkspaceService
from ..services.workspace_discovery import RepositoryInfo, discover_repositories, inspect_repo
from .protocol import McpTool

WRITE_OPERATIONS = (FETCH, PULL, PUSH, CHECKOUT)


def _schema(properties: dict, required: Iterable[str] = ()) -> dict:
    return {
        "type": "object",
        "properties": properties,
        "required": list(required),
        "additionalProperties": False,
    }


ROOTS_PROPERTY = {
    "type": "array",
    "items": {"type": "string"},
    "description": "Workspace roots to scan; defaults to GCC preferences.",
}
LIMIT_PROPERTY = {"type": "integer", "minimum": 1, "maximum": 500}
PATH_PROPERTY = {"type": "string", "description": "Absolute or relative path to a local Git worktree."}
APPROVAL_PROPERTY = {
    "type": "string",
    "description": "Single-use token shown by GCC after a human reviews the call.",
}
OPERATION_PROPERTY = {"type": "string", "enum": list(WRITE_OPERATIONS)}


@dataclass
class ToolContext:
    """Shared, injectable dependencies for all MCP tools."""

    preferences_path: Path | None = None
    roots: list[str] | None = None
    fleet: FleetOperationsService = field(default_factory=FleetOperationsService)
    task_workspaces: TaskWorkspaceService = field(default_factory=TaskWorkspaceService)
    agent_configs: AgentConfigService = field(default_factory=AgentConfigService)
    agent_attribution: AgentAttributionService = field(default_factory=AgentAttributionService)
    agent_sessions: AgentSessionService = field(default_factory=AgentSessionService)
    prompts: AgentPromptService = field(default_factory=AgentPromptService)
    runner: Callable[[Path, tuple[str, ...]], str] | None = None
    max_repositories: int = 100

    def __post_init__(self) -> None:
        preferences = PreferencesService(self.preferences_path)
        self.fleet = self.fleet or FleetOperationsService()
        self.task_workspaces = self.task_workspaces or TaskWorkspaceService()
        self.agent_configs = self.agent_configs or AgentConfigService()
        self.agent_attribution = self.agent_attribution or AgentAttributionService()
        if self.agent_sessions is None:
            self.agent_sessions = AgentSessionService(
                extra_roots=self.preferences().get("agent_log_roots") or ()
            )
        elif not self.agent_sessions.extra_roots:
            self.agent_sessions.set_extra_roots(self.preferences().get("agent_log_roots") or ())
        if self.prompts is None:
            self.prompts = AgentPromptService(preferences.path.parent / ".gccc-agent-prompts.json")
        elif self.prompts.path == Path.home() / ".gccc-agent-prompts.json":
            self.prompts.path = preferences.path.parent / ".gccc-agent-prompts.json"

    def preferences(self) -> dict:
        return PreferencesService(self.preferences_path).load()

    def repository_roots(self, override: object = None) -> list[str]:
        if isinstance(override, list) and override:
            raw = override
        elif self.roots:
            raw = self.roots
        else:
            raw = self.preferences().get("workspace_roots") or [str(Path.home())]
        return [str(Path(item).expanduser()) for item in raw if str(item).strip()]

    def repositories(self, override: object = None, limit: object = None) -> list[RepositoryInfo]:
        maximum = (
            self.max_repositories
            if limit is None
            else _limit({"limit": limit}, "limit", self.max_repositories, 1, 250)
        )
        return discover_repositories(self.repository_roots(override), max_repos=maximum)


def _limit(args: dict, key: str, default: int, minimum: int, maximum: int) -> int:
    value = args.get(key, default)
    try:
        number = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{key} must be an integer") from exc
    return max(minimum, min(maximum, number))


def _worktree(args: dict) -> Path:
    raw = str(args.get("path") or "").strip()
    if not raw:
        raise ValueError("path is required")
    path = Path(raw).expanduser().resolve()
    if not path.is_dir():
        raise ValueError(f"Folder does not exist: {path}")
    if not (path / ".git").exists():
        raise ValueError(f"Not a Git worktree: {path}")
    return path


def _operation(args: dict) -> str:
    value = str(args.get("operation") or "").strip().casefold()
    if value not in WRITE_OPERATIONS:
        raise ValueError(f"Unsupported operation: {value or '(none)'}")
    return value


def _json(value: object) -> dict:
    return json.loads(json.dumps(value, default=str))


def _list_repositories(context: ToolContext, args: dict) -> object:
    limit = _limit(args, "limit", 100, 1, 250)
    repositories = context.repositories(args.get("roots"), limit)
    return {
        "count": len(repositories),
        "roots": context.repository_roots(args.get("roots")),
        "repositories": [_json(asdict(item)) for item in repositories],
    }


def _repository_status(_context: ToolContext, args: dict) -> object:
    path = _worktree(args)
    info = inspect_repo(path)
    status = GitService(path).execute("status", "--porcelain=v1", check=False)
    payload = _json(asdict(info))
    payload["status_porcelain"] = [line for line in status.stdout.splitlines() if line.strip()]
    return payload


def _recent_commits(_context: ToolContext, args: dict) -> object:
    path = _worktree(args)
    limit = _limit(args, "limit", 20, 1, 100)
    lines = GitService(path).lines("log", "--oneline", "--decorate", f"--max-count={limit}")
    return {"path": str(path), "count": len(lines), "commits": lines}


def _fleet_status(context: ToolContext, args: dict) -> object:
    limit = _limit(args, "limit", 100, 1, 250)
    report = context.fleet.run(STATUS, context.repositories(args.get("roots"), limit))
    return _json(json.loads(report.to_json()))


def _fleet_grep(context: ToolContext, args: dict) -> object:
    pattern = str(args.get("pattern") or "").strip()
    if not pattern:
        raise ValueError("pattern is required")
    limit = _limit(args, "limit", 100, 1, 250)
    report = context.fleet.run(
        "grep", context.repositories(args.get("roots"), limit), dry_run=False, argument=pattern
    )
    return _json(json.loads(report.to_json()))


def _fleet_plan(context: ToolContext, args: dict) -> object:
    operation = _operation(args)
    limit = _limit(args, "limit", 100, 1, 250)
    report = context.fleet.run(
        operation,
        context.repositories(args.get("roots"), limit),
        dry_run=True,
        branch=str(args.get("branch") or ""),
    )
    return _json(json.loads(report.to_json()))


def _fleet_apply(context: ToolContext, args: dict) -> object:
    operation = _operation(args)
    limit = _limit(args, "limit", 100, 1, 250)
    report = context.fleet.run(
        operation,
        context.repositories(args.get("roots"), limit),
        dry_run=False,
        branch=str(args.get("branch") or ""),
    )
    return _json(json.loads(report.to_json()))


def _task_workspace_plan(context: ToolContext, args: dict) -> object:
    task = str(args.get("task") or "").strip()
    root = str(args.get("root") or "").strip()
    if not task or not root:
        raise ValueError("task and root are required")
    plan = context.task_workspaces.plan(
        context.repositories(args.get("roots")),
        task,
        root,
        branch_prefix=str(args.get("branch_prefix") or "task/"),
        base=str(args.get("base") or "HEAD"),
    )
    return _json(json.loads(plan.to_json()))


def _task_workspace_create(context: ToolContext, args: dict) -> object:
    task = str(args.get("task") or "").strip()
    root = str(args.get("root") or "").strip()
    if not task or not root:
        raise ValueError("task and root are required")
    plan = context.task_workspaces.plan(
        context.repositories(args.get("roots")),
        task,
        root,
        branch_prefix=str(args.get("branch_prefix") or "task/"),
        base=str(args.get("base") or "HEAD"),
    )
    report = context.task_workspaces.create(plan)
    return _json(json.loads(report.to_json()))


def _agent_readiness(context: ToolContext, args: dict) -> object:
    report = context.agent_configs.scan_all(context.repositories(args.get("roots")))
    return _json(json.loads(report.to_json()))


def _agent_attribution(context: ToolContext, args: dict) -> object:
    limit = _limit(args, "limit", 200, 1, 2000)
    context.agent_attribution.limit = limit
    report = context.agent_attribution.analyze_all(context.repositories(args.get("roots")))
    return _json(json.loads(report.to_json()))


def _agent_sessions(context: ToolContext, args: dict) -> object:
    report = context.agent_sessions.scan_all(context.repositories(args.get("roots")))
    return _json(json.loads(report.to_json()))


def _prompt_list(context: ToolContext, args: dict) -> object:
    repo = str(args.get("repo") or "").strip()
    prompts = context.prompts.for_scope(repo)
    return {"count": len(prompts), "prompts": [_json(asdict(item)) for item in prompts]}


def build_tools(context: ToolContext, *, allow_writes: bool = False) -> list[McpTool]:
    """Build a deterministic tool list; write tools are opt-in only."""
    read_only = [
        McpTool(
            "gccc_list_repositories",
            "List repositories",
            "Discover local Git worktrees from configured workspace roots. Read-only.",
            _schema({"roots": ROOTS_PROPERTY, "limit": LIMIT_PROPERTY}),
            lambda args: _list_repositories(context, args),
        ),
        McpTool(
            "gccc_repository_status",
            "Repository status",
            "Inspect branch, changes, upstream state and porcelain status for one local worktree. Read-only.",
            _schema({"path": PATH_PROPERTY}, ("path",)),
            lambda args: _repository_status(context, args),
        ),
        McpTool(
            "gccc_recent_commits",
            "Recent commits",
            "Read recent local commit subjects for one worktree. Read-only.",
            _schema({"path": PATH_PROPERTY, "limit": LIMIT_PROPERTY}, ("path",)),
            lambda args: _recent_commits(context, args),
        ),
        McpTool(
            "gccc_fleet_status",
            "Fleet status",
            "Summarize local Git state across all discovered repositories. Read-only.",
            _schema({"roots": ROOTS_PROPERTY, "limit": LIMIT_PROPERTY}),
            lambda args: _fleet_status(context, args),
        ),
        McpTool(
            "gccc_fleet_grep",
            "Fleet grep",
            "Search tracked files across repositories with git grep. No shell and no network. Read-only.",
            _schema(
                {
                    "pattern": {"type": "string", "description": "Literal search pattern passed as argv."},
                    "roots": ROOTS_PROPERTY,
                    "limit": LIMIT_PROPERTY,
                },
                ("pattern",),
            ),
            lambda args: _fleet_grep(context, args),
        ),
        McpTool(
            "gccc_fleet_plan",
            "Plan fleet operation",
            "Dry-run fetch, pull, push or branch creation across clean repositories. Nothing is changed.",
            _schema(
                {
                    "operation": OPERATION_PROPERTY,
                    "branch": {"type": "string", "description": "Branch name for checkout."},
                    "roots": ROOTS_PROPERTY,
                    "limit": LIMIT_PROPERTY,
                },
                ("operation",),
            ),
            lambda args: _fleet_plan(context, args),
        ),
        McpTool(
            "gccc_task_workspace_plan",
            "Plan task workspace",
            "Plan isolated worktrees and a .code-workspace file for one task. Dry-run only.",
            _schema(
                {
                    "task": {"type": "string"},
                    "root": {"type": "string", "description": "Existing parent folder for worktrees."},
                    "roots": ROOTS_PROPERTY,
                    "branch_prefix": {"type": "string"},
                    "base": {"type": "string"},
                },
                ("task", "root"),
            ),
            lambda args: _task_workspace_plan(context, args),
        ),
        McpTool(
            "gccc_agent_readiness",
            "Agent readiness",
            "Detect local agent instruction files across repositories. No Git or network call. Read-only.",
            _schema({"roots": ROOTS_PROPERTY}),
            lambda args: _agent_readiness(context, args),
        ),
        McpTool(
            "gccc_agent_attribution",
            "Agent attribution",
            "Measure agent-authored commits from local Git trailers. Read-only.",
            _schema({"roots": ROOTS_PROPERTY, "limit": LIMIT_PROPERTY}),
            lambda args: _agent_attribution(context, args),
        ),
        McpTool(
            "gccc_agent_sessions",
            "Agent sessions",
            "Read recent local agent session logs from known tools. No process inspection or network call. Read-only.",
            _schema({"roots": ROOTS_PROPERTY}),
            lambda args: _agent_sessions(context, args),
        ),
        McpTool(
            "gccc_prompt_list",
            "List prompt recipes",
            "List local non-secret agent prompt recipes, optionally scoped to one repository. Read-only.",
            _schema({"repo": {"type": "string"}}),
            lambda args: _prompt_list(context, args),
        ),
    ]

    if not allow_writes:
        return read_only

    write_tools = [
        McpTool(
            "gccc_fleet_apply",
            "Apply fleet operation",
            "Run a planned fetch, pull, push or branch creation across clean repositories. Requires human approval token.",
            _schema(
                {
                    "operation": OPERATION_PROPERTY,
                    "branch": {"type": "string"},
                    "roots": ROOTS_PROPERTY,
                    "limit": LIMIT_PROPERTY,
                    "approval_token": APPROVAL_PROPERTY,
                },
                ("operation",),
            ),
            lambda args: _fleet_apply(context, args),
            read_only=False,
        ),
        McpTool(
            "gccc_task_workspace_create",
            "Create task workspace",
            "Create isolated worktrees and a .code-workspace file. Requires human approval token.",
            _schema(
                {
                    "task": {"type": "string"},
                    "root": {"type": "string"},
                    "roots": ROOTS_PROPERTY,
                    "branch_prefix": {"type": "string"},
                    "base": {"type": "string"},
                    "approval_token": APPROVAL_PROPERTY,
                },
                ("task", "root"),
            ),
            lambda args: _task_workspace_create(context, args),
            read_only=False,
        ),
    ]
    return read_only + write_tools


__all__ = ["ToolContext", "WRITE_OPERATIONS", "build_tools"]
