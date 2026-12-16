"""Argument parser definition for the local-first ``gccc`` CLI."""

from __future__ import annotations

import argparse

from . import __version__
from .services.editor_adapter_service import (
    ADAPTERS as EDITOR_ADAPTERS,
)
from .services.fleet_operations_service import FETCH, PULL, PUSH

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


