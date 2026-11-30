"""Headless, local-first CLI for the same services used by the desktop app.

The CLI never opens a forge, launches an agent or sends telemetry. Git-only
commands work offline. ``sync`` and ``task`` are dry-run by default; ``--apply``
is the explicit human decision to run the planned operation. Remote sync is the
only CLI path that can contact a Git remote, and only after ``--apply``.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Callable, Sequence

from . import __version__
from .core.error_boundary import HANDLED_EXCEPTIONS
from .services.agent_attribution_service import AgentAttributionService
from .services.agent_config_service import AgentConfigService
from .services.agent_prompt_service import AgentPromptService
from .services.agent_session_service import AgentSessionService
from .services.editor_adapter_service import (
    ADAPTERS as EDITOR_ADAPTERS,
    EditorAdapterService,
    render_plan_lines,
)
from .services.fleet_operations_service import FETCH, GREP, PULL, PUSH, FleetOperationsService
from .services.mcp_audit_service import McpAuditService
from .services.plugin_catalog import PluginCatalogService
from .services.plugin_verification import PluginKeyRing
from .services.preferences_service import PreferencesService
from .services.task_workspace_service import TaskWorkspaceService
from .services.workspace_discovery import RepositoryInfo, discover_repositories

SYNC_OPERATIONS = (FETCH, PULL, PUSH)
REPORT_COMMANDS = (
    "status",
    "where",
    "doctor",
    "grep",
    "sync",
    "task",
    "agents",
    "prompts",
    "plugins",
    "editor",
    "audit",
)
CLI_COMMANDS = REPORT_COMMANDS + ("tui",)


def _clip(value: object, limit: int = 100) -> str:
    return " ".join(str(value).split())[:limit]


def _add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--root",
        action="append",
        dest="roots",
        metavar="FOLDER",
        help="Workspace root to scan. Repeat for multiple roots; defaults to GCC preferences or the current folder.",
    )
    parser.add_argument("--json", action="store_true", help="Print a machine-readable JSON document.")
    parser.add_argument(
        "--preferences",
        metavar="FILE",
        help="GCC preferences file. Defaults to ~/.gccc-preferences.json.",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="gccc",
        description=(
            "Local-first GitHub Command Center CLI. Git works offline; "
            "sync --apply is the only command that may contact a remote."
        ),
    )
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)

    status = commands.add_parser("status", parents=[_common_parser()], help="Show local Git state across workspace roots.")
    status.add_argument("--limit", type=int, default=250, help="Maximum repositories to inspect (1-250).")

    where = commands.add_parser("where", parents=[_common_parser()], help="List configured roots and discovered repositories.")
    where.add_argument("--limit", type=int, default=250, help="Maximum repositories to inspect (1-250).")

    doctor = commands.add_parser("doctor", parents=[_common_parser()], help="Run local-only health checks.")
    doctor.add_argument("--limit", type=int, default=250, help="Maximum repositories to inspect (1-250).")

    grep = commands.add_parser("grep", parents=[_common_parser()], help="Search tracked files in every repository.")
    grep.add_argument("pattern", help="Search text passed to git grep as a single argument.")
    grep.add_argument("--limit", type=int, default=250, help="Maximum repositories to inspect (1-250).")

    sync = commands.add_parser(
        "sync",
        parents=[_common_parser()],
        help="Plan or apply a safe fleet sync (dry-run by default).",
    )
    sync.add_argument("operation", choices=SYNC_OPERATIONS, help="Remote operation to plan or apply.")
    sync.add_argument(
        "--apply",
        action="store_true",
        help="Run the reviewed plan. Without this flag nothing changes and no remote is contacted.",
    )

    task = commands.add_parser(
        "task",
        parents=[_common_parser()],
        help="Plan or create isolated task worktrees (dry-run by default).",
    )
    task.add_argument("name", help="Human-readable task name used for the slug and branch.")
    task.add_argument("--task-root", required=True, metavar="FOLDER", help="Existing parent folder for task workspaces.")
    task.add_argument("--branch-prefix", default="task/", help="Branch prefix. Default: task/")
    task.add_argument("--base", default="HEAD", help="Starting point for new branches. Default: HEAD")
    task.add_argument("--apply", action="store_true", help="Create the planned worktrees and editor workspace.")

    agents = commands.add_parser("agents", help="Read local agent configuration, attribution and session activity.")
    agent_commands = agents.add_subparsers(dest="agent_command", required=True)
    agent_commands.add_parser("scan", parents=[_common_parser()], help="Detect local agent instruction files.")
    attribute = agent_commands.add_parser("attribute", parents=[_common_parser()], help="Parse local Git history for agent authorship.")
    attribute.add_argument("--limit", type=int, default=200, help="Commits to inspect per repository (1-1000).")
    agent_commands.add_parser("sessions", parents=[_common_parser()], help="Read recent coding-agent session logs.")

    prompts = commands.add_parser("prompts", help="Preview saved prompt recipes without launching an agent.")
    prompt_commands = prompts.add_subparsers(dest="prompt_command", required=True)
    prompt_list = prompt_commands.add_parser("list", parents=[_common_parser()], help="Render prompts and their argv-only commands.")
    prompt_list.add_argument("--repo", default="", help="Repository path used for scope and {{repo}} placeholders.")
    prompt_list.add_argument("--branch", default="", help="Value for the {{branch}} placeholder.")
    prompt_list.add_argument("--task", default="", help="Value for the {{task}} placeholder.")
    prompt_list.add_argument("--prompts-file", metavar="FILE", help="Prompt library JSON file.")

    plugins = commands.add_parser("plugins", help="Browse and verify the offline plugin catalog.")
    plugin_commands = plugins.add_subparsers(dest="plugin_command", required=True)
    plugin_list = plugin_commands.add_parser("list", parents=[_common_parser()], help="Search local plugin manifests.")
    plugin_list.add_argument(
        "--query", dest="plugin_query", default="", help="Match id, name, publisher, description, permission or command."
    )
    plugin_list.add_argument("--allowed-only", action="store_true", help="Hide manifests blocked by the trust policy.")
    plugin_list.add_argument("--catalog", dest="plugin_catalog", metavar="FILE", help="Additional user catalog JSON file.")
    plugin_list.add_argument("--keys-file", dest="plugin_keys_file", metavar="FILE", help="Publisher fingerprint file.")
    plugin_verify = plugin_commands.add_parser("verify", parents=[_common_parser()], help="Assess one catalog entry.")
    plugin_verify.add_argument("plugin_id", help="Catalog plugin id.")
    plugin_verify.add_argument("--catalog", dest="plugin_catalog", metavar="FILE", help="Additional user catalog JSON file.")
    plugin_verify.add_argument(
        "--key", dest="plugin_key", metavar="FILE", help="Publisher verification key file; never stored by GCC."
    )
    plugin_verify.add_argument(
        "--package", dest="plugin_package", metavar="FILE", help="Local package file checked against the declared SHA-256."
    )
    plugin_verify.add_argument("--keys-file", dest="plugin_keys_file", metavar="FILE", help="Publisher fingerprint file.")
    plugin_install = plugin_commands.add_parser(
        "install",
        parents=[_common_parser()],
        help="Copy a reviewed manifest into a repository (dry-run by default).",
    )
    plugin_install.add_argument("plugin_id", help="Catalog plugin id.")
    plugin_install.add_argument(
        "--target", dest="plugin_target", required=True, metavar="REPO", help="Repository receiving the manifest."
    )
    plugin_install.add_argument(
        "--apply",
        action="store_true",
        help="Write the reviewed manifest. Without this flag nothing changes.",
    )
    plugin_install.add_argument(
        "--replace",
        dest="plugin_replace",
        action="store_true",
        help="Allow replacing an already installed manifest. Without this flag installation is blocked.",
    )
    plugin_install.add_argument("--catalog", dest="plugin_catalog", metavar="FILE", help="Additional user catalog JSON file.")
    plugin_install.add_argument(
        "--key", dest="plugin_key", metavar="FILE", help="Publisher verification key file; never stored by GCC."
    )
    plugin_install.add_argument(
        "--package", dest="plugin_package", metavar="FILE", help="Local package file checked against the declared SHA-256."
    )
    plugin_install.add_argument("--keys-file", dest="plugin_keys_file", metavar="FILE", help="Publisher fingerprint file.")
    plugin_trust = plugin_commands.add_parser(
        "trust",
        parents=[_common_parser()],
        help="Manage non-secret publisher key fingerprints (dry-run by default).",
    )
    plugin_trust.add_argument("--list", action="store_true", dest="plugin_trust_list", help="List pinned publisher fingerprints.")
    plugin_trust.add_argument("--publisher", dest="plugin_trust_publisher", default="", metavar="NAME", help="Publisher to pin or unpin.")
    plugin_trust.add_argument(
        "--key", dest="plugin_trust_key", metavar="FILE", help="Verification key file; only its SHA-256 fingerprint is stored."
    )
    plugin_trust.add_argument("--remove", action="store_true", dest="plugin_trust_remove", help="Unpin the named publisher.")
    plugin_trust.add_argument(
        "--apply", action="store_true", help="Write the reviewed fingerprint change. Without this flag nothing changes."
    )
    plugin_trust.add_argument("--keys-file", dest="plugin_keys_file", metavar="FILE", help="Publisher fingerprint file.")
    plugin_trust.add_argument("--catalog", dest="plugin_catalog", metavar="FILE", help="Additional user catalog JSON file.")

    editor = commands.add_parser(
        "editor",
        help="Generate local editor tasks or run configurations (dry-run by default).",
    )
    editor_commands = editor.add_subparsers(dest="editor_command", required=True)
    for adapter in EDITOR_ADAPTERS:
        editor_task = editor_commands.add_parser(
            adapter,
            parents=[_common_parser()],
            help=f"Plan or write {adapter} tasks/run configurations in a repository.",
        )
        editor_task.add_argument(
            "--target",
            dest="editor_target",
            required=True,
            metavar="REPO",
            help="Repository receiving the reviewed tasks file.",
        )
        editor_task.add_argument(
            "--apply",
            action="store_true",
            help="Write the reviewed tasks file. Without this flag nothing changes.",
        )

    audit = commands.add_parser("audit", parents=[_common_parser()], help="Review the local MCP tool-call audit log.")
    audit.add_argument("--limit", type=int, default=200, help="Latest entries to show (1-1000).")
    audit.add_argument("--audit-log", metavar="FILE", help="Audit JSON Lines file.")

    tui = commands.add_parser("tui", parents=[_common_parser()], help="Open the portable terminal dashboard.")
    tui.add_argument("--prompts-file", metavar="FILE", help="Local prompt library JSON file.")
    tui.add_argument("--audit-log", metavar="FILE", help="Local MCP audit JSON Lines file.")
    tui.add_argument("--no-color", action="store_true", help="Disable ANSI styling even on a terminal.")
    return parser


def _common_parser() -> argparse.ArgumentParser:
    """Create a fresh parent parser; argparse cannot reuse one instance."""
    parent = argparse.ArgumentParser(add_help=False)
    _add_common(parent)
    return parent


def _emit(args: argparse.Namespace, payload: dict, lines: Sequence[str], code: int = 0) -> int:
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False, default=str))
    else:
        for line in lines:
            print(line)
    return code


def _preferences(args: argparse.Namespace) -> dict:
    return PreferencesService(args.preferences).load()


def _roots(args: argparse.Namespace, prefs: dict) -> list[str]:
    roots = args.roots or prefs.get("workspace_roots") or [str(Path.cwd())]
    return [str(Path(root).expanduser()) for root in roots]


def _limit(value: object, default: int, maximum: int) -> int:
    try:
        return max(1, min(maximum, int(value)))
    except (TypeError, ValueError):
        return default


def report_namespace(command: str, **overrides: object) -> argparse.Namespace:
    """Build a complete parser-shaped request for one shared report.

    Non-CLI surfaces (the terminal dashboard and future adapters) use this to
    call the exact same builders as ``gccc`` without reimplementing any Git,
    provider or service logic.
    """
    values: dict[str, object] = {
        "command": command,
        "roots": None,
        "json": True,
        "preferences": None,
        "limit": 250,
        "pattern": "",
        "operation": FETCH,
        "apply": False,
        "name": "",
        "task_root": "",
        "branch_prefix": "task/",
        "base": "HEAD",
        "agent_command": "scan",
        "prompt_command": "list",
        "repo": "",
        "branch": "",
        "task": "",
        "prompts_file": None,
        "audit_log": None,
        "plugin_command": "list",
        "plugin_query": "",
        "plugin_id": "",
        "plugin_target": "",
        "plugin_replace": False,
        "plugin_catalog": None,
        "plugin_key": None,
        "plugin_package": None,
        "plugin_keys_file": None,
        "plugin_trust_list": False,
        "plugin_trust_publisher": "",
        "plugin_trust_key": None,
        "plugin_trust_remove": False,
        "allowed_only": False,
        "editor_command": "vscode",
        "editor_target": "",
        "no_color": False,
    }
    values.update(overrides)
    return argparse.Namespace(**values)


def _repositories(args: argparse.Namespace, prefs: dict, maximum: int = 250) -> tuple[list[str], list[RepositoryInfo]]:
    roots = _roots(args, prefs)
    requested = getattr(args, "limit", maximum)
    return roots, discover_repositories(roots, max_repos=_limit(requested, maximum, maximum))


def _repo_payload(info: RepositoryInfo) -> dict:
    return {
        "path": str(info.path),
        "name": info.name,
        "branch": info.branch,
        "changed": info.changed,
        "ahead": info.ahead,
        "behind": info.behind,
        "upstream": info.upstream,
        "valid": info.valid,
        "error": info.error,
        "health": info.health,
        "summary": info.summary,
    }


def _inventory_summary(repos: list[RepositoryInfo]) -> dict[str, int]:
    return {
        "repositories": len(repos),
        "ready": sum(1 for info in repos if info.health == "Ready"),
        "attention": sum(1 for info in repos if info.valid and info.health != "Ready"),
        "unavailable": sum(1 for info in repos if not info.valid),
        "dirty": sum(1 for info in repos if info.changed),
        "ahead": sum(1 for info in repos if info.ahead),
        "behind": sum(1 for info in repos if info.behind),
    }


def _inventory_lines(roots: list[str], repos: list[RepositoryInfo]) -> list[str]:
    counts = _inventory_summary(repos)
    lines = [
        f"Workspace roots: {', '.join(roots)}",
        (
            f"{counts['repositories']} repositories | {counts['ready']} ready | {counts['attention']} need attention | "
            f"{counts['unavailable']} unavailable | {counts['dirty']} dirty"
        ),
    ]
    if not repos:
        lines.append("No Git repositories found. Add a root with --root or set workspace_roots in preferences.")
        return lines
    lines.append(f"{'NAME':<24} {'BRANCH':<20} {'CHANGES':>7} {'AHEAD':>6} {'BEHIND':>6}  HEALTH")
    for info in repos:
        lines.append(
            f"{_clip(info.name, 24):<24} {_clip(info.branch or 'detached', 20):<20} "
            f"{info.changed:>7} {info.ahead:>6} {info.behind:>6}  {info.health}"
        )
    return lines


def _locations(args: argparse.Namespace, prefs: dict) -> tuple[str, str]:
    preferences = Path(args.preferences or Path.home() / ".gccc-preferences.json").expanduser()
    prompts = Path(args.prompts_file).expanduser() if getattr(args, "prompts_file", "") else preferences.parent / ".gccc-agent-prompts.json"
    audit = Path(args.audit_log).expanduser() if getattr(args, "audit_log", "") else preferences.parent / ".gccc-mcp-audit.jsonl"
    return str(prompts), str(audit)


def _status_report(args: argparse.Namespace) -> tuple[dict, list[str], int]:
    prefs = _preferences(args)
    roots, repos = _repositories(args, prefs)
    payload = {
        "roots": roots,
        "summary": _inventory_summary(repos),
        "repositories": [_repo_payload(info) for info in repos],
    }
    return payload, _inventory_lines(roots, repos), 0


def _where_report(args: argparse.Namespace) -> tuple[dict, list[str], int]:
    prefs = _preferences(args)
    roots, repos = _repositories(args, prefs)
    root_rows = []
    for root in roots:
        resolved = str(Path(root).resolve()).casefold()
        count = sum(1 for info in repos if str(info.path).casefold().startswith(resolved))
        root_rows.append({"root": root, "exists": Path(root).is_dir(), "repositories": count})
    locations = [{"name": info.name, "path": str(info.path)} for info in repos]
    payload = {
        "summary": f"{len(roots)} root(s), {len(repos)} repositories",
        "roots": root_rows,
        "repositories": locations,
    }
    lines = [f"Configured roots ({len(roots)}):"]
    for row in root_rows:
        state = "present" if row["exists"] else "missing"
        lines.append(f"  {row['root']} [{state}, {row['repositories']} repos]")
    lines.append(f"Repositories ({len(repos)}):")
    lines.extend(f"  {item['name']} -> {item['path']}" for item in locations)
    if not locations:
        lines.append("  none found")
    return payload, lines, 0


def _git_version() -> tuple[bool, str]:
    if shutil.which("git") is None:
        return False, "git was not found on PATH"
    try:
        process = subprocess.run(
            ["git", "--version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError, UnicodeError) as exc:
        return False, f"git --version failed: {exc}"
    if process.returncode != 0:
        return False, _clip(process.stderr or process.stdout or "git --version failed")
    return True, _clip(process.stdout)


def _doctor_report(args: argparse.Namespace) -> tuple[dict, list[str], int]:
    prefs = _preferences(args)
    roots, repos = _repositories(args, prefs)
    available, detail = _git_version()
    checks = [{"name": "Git available", "status": "ok" if available else "fail", "detail": detail}]
    missing = [root for root in roots if not Path(root).is_dir()]
    checks.append(
        {
            "name": "Workspace roots",
            "status": "warn" if missing else "ok",
            "detail": f"Missing: {', '.join(missing)}" if missing else f"{len(roots)} root(s) available",
        }
    )
    checks.append(
        {
            "name": "Repositories discovered",
            "status": "ok" if repos else "warn",
            "detail": f"{len(repos)} local repository(ies) found",
        }
    )
    counts = _inventory_summary(repos)
    unhealthy = counts["unavailable"] + counts["dirty"] + counts["ahead"] + counts["behind"]
    checks.append(
        {
            "name": "Working tree health",
            "status": "warn" if unhealthy else "ok",
            "detail": f"{counts['unavailable']} unavailable, {counts['dirty']} dirty, {counts['ahead']} ahead, {counts['behind']} behind",
        }
    )
    checks.append(
        {
            "name": "Agent readiness",
            "status": "ok",
            "detail": AgentConfigService().scan_all(repos).summary,
        }
    )
    _, audit_path = _locations(args, prefs)
    checks.append(
        {
            "name": "MCP audit log",
            "status": "ok" if Path(audit_path).exists() else "warn",
            "detail": f"{audit_path} ({'present' if Path(audit_path).exists() else 'no calls recorded yet'})",
        }
    )
    failed = any(check["status"] == "fail" for check in checks)
    warnings = sum(1 for check in checks if check["status"] == "warn")
    summary = f"Doctor found {warnings} warning(s) and {sum(1 for check in checks if check['status'] == 'fail')} failure(s)"
    payload = {"ok": not failed, "summary": summary, "checks": checks}
    lines = [summary]
    lines.extend(f"{check['status'].upper():<4} {check['name']}: {check['detail']}" for check in checks)
    return payload, lines, 1 if failed else 0


def _fleet_lines(label: str, report) -> list[str]:
    summary = ", ".join(f"{key} {value}" for key, value in report.summary.items())
    lines = [f"{label}: {summary}"]
    if not report.results:
        lines.append("No repositories were inspected.")
        return lines
    lines.append(f"{'NAME':<24} {'ACTION':<9} {'MS':>6}  REASON / OUTPUT")
    for result in report.results:
        detail = result.output or result.reason
        lines.append(
            f"{_clip(result.name, 24):<24} {_clip(result.action, 9):<9} {result.duration_ms:>6}  {_clip(detail, 120)}"
        )
    return lines


def _grep_report(args: argparse.Namespace) -> tuple[dict, list[str], int]:
    prefs = _preferences(args)
    _roots, repos = _repositories(args, prefs)
    report = FleetOperationsService().run(GREP, repos, argument=args.pattern, dry_run=False)
    payload = {"search": args.pattern, **json.loads(report.to_json())}
    lines = [f"Tracked-file search: {args.pattern}"] + _fleet_lines("Search", report)[1:]
    return payload, lines, 0


def _sync_report(args: argparse.Namespace) -> tuple[dict, list[str], int]:
    prefs = _preferences(args)
    roots, repos = _repositories(args, prefs, maximum=250)
    report = FleetOperationsService().run(args.operation, repos, dry_run=not args.apply)
    mode = "APPLY" if args.apply else "DRY RUN"
    payload = {"roots": roots, "mode": mode, **json.loads(report.to_json())}
    lines = [f"Sync {args.operation} [{mode}] across {len(repos)} repositories"]
    lines.extend(_fleet_lines("Results", report))
    if not args.apply:
        lines.append("Review the plan, then rerun with --apply to make changes.")
    return payload, lines, 0


def _task_lines(title: str, items: Sequence[object]) -> list[str]:
    lines = [title]
    lines.append(f"{'NAME':<24} {'ACTION':<9}  REASON")
    for item in items:
        lines.append(
            f"{_clip(getattr(item, 'name', ''), 24):<24} {_clip(getattr(item, 'action', ''), 9):<9}  "
            f"{_clip(getattr(item, 'reason', '') or getattr(item, 'output', ''), 120)}"
        )
    return lines


def _task_report(args: argparse.Namespace) -> tuple[dict, list[str], int]:
    prefs = _preferences(args)
    _roots, repos = _repositories(args, prefs)
    service = TaskWorkspaceService()
    plan = service.plan(
        repos,
        args.name,
        args.task_root,
        branch_prefix=args.branch_prefix,
        base=args.base,
    )
    if not args.apply:
        payload = {"mode": "dry-run", **json.loads(plan.to_json())}
        counts = {"planned": 0, "skipped": 0}
        for item in plan.repositories:
            counts[item.action] = counts.get(item.action, 0) + 1
        lines = [f"Task '{plan.task}' -> {plan.branch_prefix} | planned {counts['planned']}, skipped {counts['skipped']}"]
        lines.extend(_task_lines("Review the plan:", plan.repositories))
        lines.append("Nothing was created. Rerun with --apply to create the worktrees.")
        return payload, lines, 0

    report = service.create(plan)
    payload = {"mode": "apply", **json.loads(report.to_json())}
    summary = report.summary
    lines = [
        (
            f"Task '{report.task}': created {summary.get('created', 0)}, skipped {summary.get('skipped', 0)}, "
            f"errors {summary.get('error', 0)}"
        )
    ]
    if report.workspace_file:
        lines.append(f"Workspace file: {report.workspace_file}")
    lines.extend(_task_lines("Results:", report.results))
    return payload, lines, 1 if summary.get("error", 0) else 0


def _agents_report(args: argparse.Namespace) -> tuple[dict, list[str], int]:
    prefs = _preferences(args)
    _roots, repos = _repositories(args, prefs)
    if args.agent_command == "scan":
        report = AgentConfigService().scan_all(repos)
        payload = json.loads(report.to_json())
        lines = [report.summary]
        lines.append(f"{'REPO':<28} {'AGENTS':<24} DETAIL")
        for item in report.repositories:
            lines.append(
                f"{_clip(item.name, 28):<28} {_clip(', '.join(item.agents), 24):<24} {_clip(item.summary, 100)}"
            )
        return payload, lines, 0

    if args.agent_command == "attribute":
        report = AgentAttributionService().analyze_all(repos)
        payload = json.loads(report.to_json())
        lines = [report.summary]
        lines.append(f"{'REPO':<28} {'AGENT COMMITS':>13} {'SHARE':>7}  DETAIL")
        for item in report.repositories:
            lines.append(
                f"{_clip(item.name, 28):<28} {item.agent_commits:>13} {item.percent:>6.1f}%  {_clip(item.summary, 100)}"
            )
        return payload, lines, 0

    report = AgentSessionService(extra_roots=prefs.get("agent_log_roots") or ()).scan_all(repos)
    payload = json.loads(report.to_json())
    lines = [report.summary]
    lines.extend(f"  {_clip(session.summary, 180)}" for session in report.sessions)
    if not report.sessions:
        lines.append("  No recent local agent sessions found.")
    return payload, lines, 0


def _prompts_report(args: argparse.Namespace) -> tuple[dict, list[str], int]:
    prefs = _preferences(args)
    prompts_path, _audit = _locations(args, prefs)
    service = AgentPromptService(prompts_path)
    rows = []
    for prompt in service.for_scope(args.repo or ""):
        rendered = service.render(
            prompt,
            repo=args.repo,
            branch=args.branch,
            task=args.task,
        )
        rows.append(
            {
                "name": prompt.name,
                "agent": prompt.agent,
                "scope": prompt.scope,
                "tags": list(prompt.tags),
                "description": prompt.description,
                "prompt": rendered,
                "command": list(service.command_for(prompt, rendered)),
            }
        )
    payload = {"summary": f"{len(rows)} prompt(s) previewed; no agent was launched", "prompts": rows}
    lines = [payload["summary"]]
    for row in rows:
        lines.append(f"{row['name']} [{row['agent']}] {row['description']}")
        lines.append(f"  Prompt: {_clip(row['prompt'], 160)}")
        lines.append(f"  Command: {_clip(' '.join(row['command']) or 'none (copy the prompt manually)', 160)}")
    if not rows:
        lines.append("No prompts match this scope. Add them in Home -> Agent prompts.")
    return payload, lines, 0


def _keys_path(args: argparse.Namespace) -> str:
    default = Path(args.preferences or Path.home() / ".gccc-preferences.json").expanduser().parent / ".gccc-plugin-keys.json"
    return str(Path(getattr(args, "plugin_keys_file", None) or default).expanduser())


def _plugin_catalog(args: argparse.Namespace, prefs: dict) -> tuple[PluginCatalogService, str, str]:
    default = Path(args.preferences or Path.home() / ".gccc-preferences.json").expanduser().parent / ".gccc-plugin-catalog.json"
    catalog = args.plugin_catalog or str(default)
    keys = _keys_path(args)
    service = PluginCatalogService(
        catalog_path=catalog,
        roots=_roots(args, prefs),
        keyring_path=keys,
        verification_key=getattr(args, "plugin_key", None),
        package=getattr(args, "plugin_package", None),
    )
    return service, catalog, keys


def _plugins_report(args: argparse.Namespace) -> tuple[dict, list[str], int]:
    prefs = _preferences(args)
    service, catalog, keys = _plugin_catalog(args, prefs)

    if args.plugin_command == "trust":
        keyring = PluginKeyRing(keys)
        pinned = keyring.load()
        publisher = args.plugin_trust_publisher.strip()
        if args.plugin_trust_list:
            rows = [{"publisher": name, "fingerprint": digest} for name, digest in pinned.items()]
            payload = {"mode": "list", "keys_file": keys, "publishers": rows}
            lines = [f"{len(rows)} publisher fingerprint(s) pinned at {keys}"]
            lines.extend(f"  {row['publisher']}: {row['fingerprint']}" for row in rows)
            if not rows:
                lines.append("  No publisher keys are pinned. Signatures are not trusted by default.")
            return payload, lines, 0
        if not publisher:
            raise ValueError("Use --list or provide --publisher NAME")

        if args.plugin_trust_remove:
            updated = dict(pinned)
            existed = publisher in updated
            updated.pop(publisher, None)
            fingerprint = ""
            action = "remove" if existed else "unchanged"
            reason = f"Unpin '{publisher}'" if existed else f"'{publisher}' is not pinned"
        else:
            if not args.plugin_trust_key:
                raise ValueError("--key FILE is required unless --remove is used")
            try:
                key = Path(args.plugin_trust_key).expanduser().read_bytes()
            except HANDLED_EXCEPTIONS as exc:
                raise ValueError(f"Could not read verification key: {exc}") from exc
            fingerprint = PluginKeyRing.fingerprint(key)
            updated = dict(pinned)
            updated[publisher] = fingerprint
            action = "replace" if publisher in pinned else "pin"
            reason = f"Pin '{publisher}' by SHA-256 fingerprint; key material is never stored"

        if not args.apply:
            payload = {
                "mode": "dry-run",
                "action": action,
                "publisher": publisher,
                "fingerprint": fingerprint,
                "keys_file": keys,
            }
            lines = [f"{action} {publisher} -> {keys}", reason]
            lines.append("Nothing was changed. Rerun with --apply to save the reviewed fingerprint.")
            return payload, lines, 0

        saved = keyring.save(updated)
        payload = {
            "mode": "apply",
            "action": action,
            "publisher": publisher,
            "fingerprint": fingerprint,
            "keys_file": keys,
            "publishers": sorted(saved),
        }
        lines = [f"{action} {publisher}: saved fingerprint to {keys}", reason]
        return payload, lines, 0

    if args.plugin_command == "list":
        pinned = PluginKeyRing(keys).load()
        report = service.list_entries(query=args.plugin_query, allowed_only=args.allowed_only)
        payload = {"catalog": catalog, "publisher_keys": sorted(pinned), **json.loads(report.to_json())}
        lines = [report.summary, f"Catalog file: {catalog}"]
        lines.append(f"{'ID':<30} {'NAME':<24} {'STATE':<9} SOURCE")
        for entry in report.entries:
            state = "allowed" if entry.allowed else "blocked"
            lines.append(
                f"{_clip(entry.plugin_id, 30):<30} {_clip(entry.name, 24):<24} {state:<9} {entry.source}"
            )
        if not report.entries:
            lines.append("  No plugin manifests matched this search.")
        lines.append(f"Publisher fingerprints pinned: {len(pinned)} (key material is never stored)")
        return payload, lines, 0

    entry = service.get(args.plugin_id)
    if entry is None:
        payload = {"catalog": catalog, "plugin_id": args.plugin_id, "error": "Plugin not found."}
        return payload, [f"Plugin '{args.plugin_id}' was not found in the local catalog."], 1

    if args.plugin_command == "verify":
        payload = {"catalog": catalog, **entry.to_dict()}
        state = "allowed" if entry.allowed else "blocked"
        lines = [
            f"{entry.name} [{entry.plugin_id}] {entry.version} - {state}",
            f"Publisher: {entry.publisher or 'unspecified'} ({'trusted' if entry.trusted else 'not trusted'})",
            f"Command: {' '.join(entry.command)}",
            f"Permissions: {', '.join(entry.permissions) or 'none'}",
            f"Source: {entry.source} ({entry.path})",
        ]
        lines.extend(f"ERROR: {_clip(item, 160)}" for item in entry.errors)
        lines.extend(f"WARNING: {_clip(item, 160)}" for item in entry.warnings)
        verification = entry.verification
        if verification is not None:
            lines.insert(1, f"Verification: {verification.state} - {verification.summary}")
        if not entry.errors and not entry.warnings:
            lines.append("No assessment issues found.")
        code = 0 if entry.allowed and (verification is None or verification.state != "invalid") else 1
        return payload, lines, code

    plan = service.install_plan(
        entry, args.plugin_target, replace=getattr(args, "plugin_replace", False)
    )
    if not args.apply:
        payload = {"mode": "dry-run", "catalog": catalog, **plan.to_dict()}
        lines = [f"Install {entry.name} [{entry.plugin_id}] -> {plan.destination} ({plan.action})", plan.reason]
        if plan.allowed:
            lines.append("Nothing was installed. Rerun with --apply to copy the reviewed manifest.")
        else:
            lines.extend(f"ERROR: {_clip(item, 160)}" for item in plan.errors)
        return payload, lines, 0

    if not plan.allowed:
        payload = {"mode": "apply", "catalog": catalog, **plan.to_dict()}
        lines = [f"Blocked install: {plan.reason}"]
        lines.extend(f"ERROR: {_clip(item, 160)}" for item in plan.errors)
        return payload, lines, 1

    result = service.install(plan)
    payload = {"mode": "apply", "catalog": catalog, **result.to_dict()}
    lines = [f"Installed {entry.name} [{entry.plugin_id}] -> {result.destination}", result.reason]
    return payload, lines, 0 if result.ok else 1


def _editor_report(args: argparse.Namespace) -> tuple[dict, list[str], int]:
    service = EditorAdapterService()
    plan = service.plan(args.editor_command, args.editor_target)
    if not args.apply:
        payload = {"mode": "dry-run", **plan.to_dict()}
        lines = render_plan_lines(plan)
        if plan.allowed:
            lines.append("Nothing was written. Rerun with --apply to save the reviewed tasks.")
        return payload, lines, 0

    if not plan.allowed:
        payload = {"mode": "apply", **plan.to_dict()}
        lines = [f"Blocked editor tasks: {plan.reason}"]
        lines.extend(f"ERROR: {_clip(item, 160)}" for item in plan.errors)
        return payload, lines, 1

    result = service.apply(plan)
    payload = {
        "mode": "apply",
        "editor": plan.editor,
        "repository": plan.repository,
        "destination": plan.destination,
        **result.to_dict(),
    }
    lines = [f"{result.editor} tasks: {result.reason}"]
    lines.extend(f"WARNING: {_clip(item, 160)}" for item in result.warnings)
    return payload, lines, 0 if result.ok else 1


def _audit_report(args: argparse.Namespace) -> tuple[dict, list[str], int]:
    prefs = _preferences(args)
    _prompts, audit_path = _locations(args, prefs)
    report = McpAuditService(audit_path).read(limit=args.limit)
    payload = json.loads(report.to_json())
    lines = [report.summary]
    lines.append(f"{'TIME':<25} {'CLIENT':<18} {'TOOL':<28} {'OUTCOME':<18} APPROVAL")
    for entry in report.entries:
        lines.append(
            f"{_clip(entry.timestamp, 25):<25} {_clip(entry.client, 18):<18} "
            f"{_clip(entry.tool, 28):<28} {_clip(entry.outcome, 18):<18} {entry.approval}"
        )
    if not report.entries:
        lines.append("  No MCP tool calls have been recorded on this machine.")
    return payload, lines, 0


REPORT_BUILDERS: dict[str, Callable[[argparse.Namespace], tuple[dict, list[str], int]]] = {
    "status": _status_report,
    "where": _where_report,
    "doctor": _doctor_report,
    "grep": _grep_report,
    "sync": _sync_report,
    "task": _task_report,
    "agents": _agents_report,
    "prompts": _prompts_report,
    "plugins": _plugins_report,
    "editor": _editor_report,
    "audit": _audit_report,
}


def build_report(args: argparse.Namespace) -> tuple[dict, list[str], int]:
    """Return the payload, readable lines and exit code for one CLI report."""
    return REPORT_BUILDERS[args.command](args)


def _cmd_tui(args: argparse.Namespace) -> int:
    from .tui import main as tui_main

    forwarded: list[str] = []
    if args.preferences:
        forwarded.extend(["--preferences", args.preferences])
    for root in args.roots or ():
        forwarded.extend(["--root", root])
    if args.prompts_file:
        forwarded.extend(["--prompts-file", args.prompts_file])
    if args.audit_log:
        forwarded.extend(["--audit-log", args.audit_log])
    if args.no_color:
        forwarded.append("--no-color")
    return tui_main(forwarded)


def _emit_report(args: argparse.Namespace) -> int:
    payload, lines, code = build_report(args)
    return _emit(args, payload, lines, code)


HANDLERS: dict[str, Callable[[argparse.Namespace], int]] = {
    command: _emit_report for command in REPORT_COMMANDS
}
HANDLERS["tui"] = _cmd_tui


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return HANDLERS[args.command](args)
    except HANDLED_EXCEPTIONS as exc:
        print(f"gccc: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = [
    "CLI_COMMANDS",
    "EDITOR_ADAPTERS",
    "REPORT_COMMANDS",
    "SYNC_OPERATIONS",
    "build_parser",
    "build_report",
    "main",
    "report_namespace",
]
