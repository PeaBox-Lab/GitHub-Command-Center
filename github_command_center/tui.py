"""Portable, stdlib-only terminal dashboard over the shared GCC reports.

This is a surface, not a second implementation. Every panel calls
:func:`github_command_center.cli.build_report`, so Git safety rules, local-only
agent reads and MCP audit sanitization stay in one place. Nothing is fetched in
the background: reports appear only after the user enters a command. The only
mutating paths are ``sync`` and ``task`` plans followed by an explicit,
confirmed ``apply``.
"""

from __future__ import annotations

import argparse
import os
import shlex
import shutil
import sys
from dataclasses import dataclass, field
from typing import Callable, Sequence

from . import __version__
from .cli import EDITOR_ADAPTERS, SYNC_OPERATIONS, build_report, report_namespace
from .core.error_boundary import HANDLED_EXCEPTIONS

PANELS = (
    "overview",
    "repositories",
    "where",
    "doctor",
    "grep",
    "sync",
    "agents",
    "plugins",
    "editor",
    "prompts",
    "audit",
    "help",
)
AGENT_COMMANDS = ("scan", "attribute", "sessions")
MAX_BODY_LINES = 48

ALIASES = {
    "1": "overview",
    "overview": "overview",
    "home": "overview",
    "status": "overview",
    "2": "repositories",
    "repos": "repositories",
    "repositories": "repositories",
    "3": "where",
    "roots": "where",
    "4": "doctor",
    "health": "doctor",
    "5": "grep",
    "6": "sync",
    "7": "agents",
    "8": "prompts",
    "9": "audit",
    "where": "where",
    "doctor": "doctor",
    "grep": "grep",
    "sync": "sync",
    "agents": "agents",
    "plugins": "plugins",
    "editor": "editor",
    "prompts": "prompts",
    "audit": "audit",
    "task": "task",
    "?": "help",
    "help": "help",
}

HELP_LINES = (
    "Commands (all local; no account, forge call or agent launch):",
    "  overview | repos | where | doctor        Read-only portfolio views",
    "  grep TEXT                                 Search tracked files",
    "  sync fetch|pull|push                      Dry-run a safe fleet plan",
    "  task NAME --root FOLDER                   Dry-run task worktrees",
    "  agents scan|attribute|sessions            Local agent reports",
    "  plugins [QUERY]                           Browse the offline plugin catalog",
    "  editor vscode|cursor|jetbrains --target REPO  Plan local editor tasks",
    "  prompts [TASK]                            Render prompt previews only",
    "  audit                                     Review the local MCP tool log",
    "  apply                                     Run the reviewed plan after confirmation",
    "  refresh | quit                            Reload this panel / leave",
    "Numbers 1-9 are shortcuts for most panels; plugins and editor are typed by name. Applying a plan changes local state; sync apply may contact a remote.",
)


def _fit(value: object, limit: int = 100) -> str:
    text = str(value)
    if len(text) <= limit:
        return text
    return text[: max(0, limit - 3)] + "..." if limit > 3 else text[:limit]


def _tokenize(line: str) -> list[str]:
    """Split a command while keeping quoted Windows paths reasonably intact."""
    try:
        parts = shlex.split(line, posix=False)
    except ValueError:
        parts = line.split()
    return [part.strip("\"'") for part in parts if part.strip()]


@dataclass(slots=True)
class PendingPlan:
    """A reviewed plan that is the only thing ``apply`` is allowed to run."""

    label: str
    panel: str
    args: argparse.Namespace


@dataclass(slots=True)
class DashboardState:
    panel: str = "overview"
    title: str = "Overview"
    lines: list[str] = field(default_factory=list)
    status: str = "Ready. Type help for commands."
    report: dict = field(default_factory=dict)
    pending: PendingPlan | None = None
    last_command: str = "overview"


class Renderer:
    """Small, dependency-free renderer with a stable active-panel signal."""

    def __init__(self, write: Callable[[str], None], *, color: bool = False, width: int | None = None):
        self.write = write
        self.color = color
        self.width = width or min(max(60, shutil.get_terminal_size((100, 24)).columns), 140)

    def _strong(self, text: str) -> str:
        return f"\033[1m{text}\033[0m" if self.color else text

    def render(self, state: DashboardState) -> None:
        rail = " ".join(f"[{panel}]" if panel == state.panel else panel for panel in PANELS)
        visible = [f"GitHub Command Center {__version__} - local dashboard", rail, "-" * self.width, state.title]
        if state.pending:
            visible.append(f"Pending reviewed plan: {state.pending.label} (type apply to run it)")
        visible.append(f"Status: {state.status}")
        visible.append("")
        visible.extend(state.lines[:MAX_BODY_LINES])
        if len(state.lines) > MAX_BODY_LINES:
            visible.append(f"... {len(state.lines) - MAX_BODY_LINES} more line(s)")
        visible.append("")
        visible.append("gccc> (type help for commands, quit to exit)")
        for line in visible:
            self.write(self._strong(line) if line in {state.title, rail} else _fit(line, self.width))


class Dashboard:
    """Command loop that presents shared reports without calling services on render."""

    def __init__(
        self,
        *,
        preferences: str | None = None,
        roots: Sequence[str] | None = None,
        prompts_file: str | None = None,
        audit_log: str | None = None,
        reader: Callable[[str], str] | None = None,
        writer: Callable[[str], None] | None = None,
        confirm: Callable[[str], str] | None = None,
        color: bool = False,
        width: int | None = None,
    ):
        self.preferences = preferences
        self.roots = list(roots or ())
        self.prompts_file = prompts_file
        self.audit_log = audit_log
        self.reader = reader or self._read_line
        self.writer = writer or (lambda text: print(text))
        self.confirm = confirm or self._confirm
        self.state = DashboardState()
        self.renderer = Renderer(self.writer, color=color, width=width)

    @staticmethod
    def _read_line(prompt: str) -> str:
        return input(prompt)

    def _confirm(self, prompt: str) -> str:
        self.writer(prompt)
        return self.reader("")

    def _args(self, command: str, **overrides: object) -> argparse.Namespace:
        values: dict[str, object] = {
            "preferences": self.preferences,
            "roots": self.roots or None,
            "prompts_file": self.prompts_file,
            "audit_log": self.audit_log,
        }
        values.update(overrides)
        return report_namespace(command, **values)

    def _show(
        self,
        panel: str,
        title: str,
        args: argparse.Namespace,
        *,
        keep_pending: bool = True,
    ) -> bool:
        try:
            payload, lines, _code = build_report(args)
        except HANDLED_EXCEPTIONS as exc:
            self.state.panel = panel
            self.state.title = title
            self.state.lines = [f"Error: {exc}"]
            self.state.status = f"{title} failed: {exc}"
            if panel != "help" and not keep_pending:
                self.state.pending = None
            return False
        self.state.panel = panel
        self.state.title = title
        self.state.lines = lines
        self.state.report = payload
        self.state.status = f"{title} loaded from local data"
        if not keep_pending:
            self.state.pending = None
        return True

    def _plan(self, label: str, panel: str, command: str, **kwargs: object) -> bool:
        kwargs.pop("apply", None)
        args = self._args(command, apply=False, **kwargs)
        ok = self._show(panel, f"{label} [DRY RUN]", args, keep_pending=False)
        if ok:
            self.state.pending = PendingPlan(label=label, panel=panel, args=args)
            self.state.status = f"{label} planned; type apply to review and run it"
        return ok

    def _apply(self) -> bool:
        pending = self.state.pending
        if pending is None:
            self.state.status = "No reviewed plan. Run sync fetch/pull/push or task NAME --root FOLDER first."
            return True
        answer = self.confirm(f"Apply reviewed {pending.label}? This changes local state; type yes: ")
        if answer.strip().lower() != "yes":
            self.state.status = f"Cancelled {pending.label}; nothing changed."
            return True
        pending.args.apply = True
        ok = self._show(pending.panel, f"{pending.label} [APPLY]", pending.args, keep_pending=False)
        if ok:
            self.state.status = f"Applied reviewed plan: {pending.label}"
        return ok

    def _help(self) -> None:
        self.state.panel = "help"
        self.state.title = "Help"
        self.state.lines = list(HELP_LINES)
        self.state.status = "Commands are read-only unless you plan, then explicitly apply."

    def _overview(self) -> bool:
        ok = self._show("overview", "Overview", self._args("status"))
        if not ok:
            return False
        try:
            doctor, _lines, _code = build_report(self._args("doctor"))
        except HANDLED_EXCEPTIONS as exc:
            self.state.status = f"Overview loaded; doctor unavailable: {exc}"
            return True
        self.state.lines = list(self.state.lines) + ["", f"Doctor: {doctor['summary']}"]
        return True

    def _refresh(self) -> bool:
        command = self.state.last_command
        if command.split() and command.split()[0].lower() in {"r", "refresh"}:
            command = "overview"
        return self.handle(command)

    def handle(self, raw: str) -> bool:
        """Handle one command. Return False only when the user wants to quit."""
        line = raw.strip()
        if not line:
            return True
        parts = _tokenize(line)
        command = ALIASES.get(parts[0].lower(), parts[0].lower())

        if command in {"q", "quit", "exit"}:
            return False
        if command in {"r", "refresh"}:
            return self._refresh()
        if command == "apply":
            self.state.last_command = line
            self._apply()
            return True

        self.state.last_command = line
        if command == "help":
            self._help()
            return True
        if command == "overview":
            self._overview()
            return True
        if command == "repositories":
            self._show("repositories", "Repositories", self._args("status"))
            return True
        if command == "where":
            self._show("where", "Workspace roots", self._args("where"))
            return True
        if command == "doctor":
            self._show("doctor", "Doctor", self._args("doctor"))
            return True
        if command == "audit":
            self._show("audit", "MCP activity", self._args("audit"))
            return True
        if command == "grep":
            pattern = " ".join(parts[1:]).strip()
            if not pattern:
                self.state.status = "Usage: grep TEXT"
                return True
            self._show("grep", f"Search: {pattern}", self._args("grep", pattern=pattern))
            return True

        if command == "sync":
            operation = parts[1].lower() if len(parts) > 1 else SYNC_OPERATIONS[0]
            if operation not in SYNC_OPERATIONS:
                self.state.status = f"Usage: sync {'|'.join(SYNC_OPERATIONS)}"
                return True
            self._plan(f"sync {operation}", "sync", "sync", operation=operation)
            return True

        if command == "agents":
            subcommand = parts[1].lower() if len(parts) > 1 else AGENT_COMMANDS[0]
            if subcommand not in AGENT_COMMANDS:
                self.state.status = f"Usage: agents {'|'.join(AGENT_COMMANDS)}"
                return True
            self._show("agents", f"Agents - {subcommand}", self._args("agents", agent_command=subcommand))
            return True

        if command == "plugins":
            query = " ".join(parts[1:]).strip()
            self._show(
                "plugins",
                f"Plugin catalog: {query}" if query else "Plugin catalog",
                self._args("plugins", plugin_command="list", plugin_query=query),
            )
            return True

        if command == "editor":
            adapter = parts[1].lower() if len(parts) > 1 else "vscode"
            if adapter not in EDITOR_ADAPTERS:
                self.state.status = f"Usage: editor {'|'.join(EDITOR_ADAPTERS)} --target REPO"
                return True
            target = ""
            index = 2
            while index < len(parts):
                if parts[index] in {"--target", "-t"} and index + 1 < len(parts):
                    target = parts[index + 1]
                    index += 2
                    continue
                index += 1
            if not target:
                self.state.status = f"Usage: editor {'|'.join(EDITOR_ADAPTERS)} --target REPO"
                return True
            self._plan(
                f"editor {adapter}",
                "editor",
                "editor",
                editor_command=adapter,
                editor_target=target,
            )
            return True

        if command == "prompts":
            task = " ".join(parts[1:]).strip()
            self._show("prompts", "Prompt previews", self._args("prompts", task=task))
            return True

        if command == "task":
            name_parts: list[str] = []
            root = ""
            index = 1
            while index < len(parts):
                if parts[index] in {"--root", "-r"} and index + 1 < len(parts):
                    root = parts[index + 1]
                    index += 2
                    continue
                name_parts.append(parts[index])
                index += 1
            name = " ".join(name_parts).strip()
            if not name or not root:
                self.state.status = "Usage: task NAME --root FOLDER"
                return True
            self._plan(f"task {name}", "repositories", "task", name=name, task_root=root)
            return True

        self.state.status = f"Unknown command '{command}'. Type help for commands."
        return True

    def run(self) -> int:
        self.handle("overview")
        self.renderer.render(self.state)
        while True:
            try:
                raw = self.reader("gccc> ")
            except (EOFError, KeyboardInterrupt):
                break
            if not self.handle(raw):
                break
            self.renderer.render(self.state)
        return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="gccc-tui",
        description="Portable local-first terminal dashboard over the shared GCC reports.",
    )
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--preferences", metavar="FILE", help="GCC preferences file.")
    parser.add_argument("--root", action="append", dest="roots", metavar="FOLDER", help="Workspace root; repeatable.")
    parser.add_argument("--prompts-file", metavar="FILE", help="Local prompt library JSON file.")
    parser.add_argument("--audit-log", metavar="FILE", help="Local MCP audit JSON Lines file.")
    parser.add_argument("--no-color", action="store_true", help="Disable ANSI styling.")
    return parser


def _color_default() -> bool:
    return sys.stdout.isatty() and not os.getenv("NO_COLOR")


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    dashboard = Dashboard(
        preferences=args.preferences,
        roots=args.roots,
        prompts_file=args.prompts_file,
        audit_log=args.audit_log,
        color=not args.no_color and _color_default(),
    )
    try:
        return dashboard.run()
    except HANDLED_EXCEPTIONS as exc:
        print(f"gccc-tui: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = ["Dashboard", "DashboardState", "PANELS", "Renderer", "build_parser", "main"]
