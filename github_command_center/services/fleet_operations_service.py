"""Safe, parallel operations across many repositories.

Fleet work is dry-run by default. Mutating commands refuse dirty, divergent or
unavailable worktrees and explain the reason per repository. The service is
UI-free and accepts an injected runner, so the same engine can serve a desktop
dialog, a CLI or an agent surface later.
"""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterable, Sequence

from ..core.error_boundary import HANDLED_EXCEPTIONS, report_error
from .git_service import GitCommandError
from .workspace_discovery import RepositoryInfo, inspect_repo

GitRunner = Callable[[Path, tuple[str, ...]], str]
CommandRunner = Callable[[Path, tuple[str, ...]], str]

STATUS = "status"
FETCH = "fetch"
PULL = "pull"
PUSH = "push"
CHECKOUT = "checkout"
EXEC = "exec"
GREP = "grep"
OPERATIONS = (STATUS, FETCH, PULL, PUSH, CHECKOUT, EXEC, GREP)


def _path_key(value: str | Path) -> str:
    return str(Path(value).expanduser().resolve())


def _valid_branch(value: str) -> bool:
    """Reject names Git could interpret as an option or an invalid ref."""
    if not value or value.startswith("-") or ".." in value or "@{" in value:
        return False
    if value.endswith(".lock") or any(char.isspace() for char in value):
        return False
    return all(char.isalnum() or char in "._/-" for char in value)


def _command_args(value: str) -> tuple[str, ...]:
    """Split a user command into argv; never pass it through a shell."""
    args = shlex.split(value, posix=os.name != "nt")
    if not args:
        raise ValueError("A command is required")
    return tuple(args)


@dataclass(slots=True)
class FleetResult:
    """One repository's decision or command result."""

    path: str
    name: str
    operation: str
    action: str  # report | planned | run | skipped | error
    reason: str = ""
    output: str = ""
    duration_ms: int = 0

    @classmethod
    def from_dict(cls, value: object) -> FleetResult | None:
        if not isinstance(value, dict) or not value.get("path"):
            return None
        return cls(
            path=str(value["path"]),
            name=str(value.get("name") or Path(str(value["path"])).name),
            operation=str(value.get("operation") or STATUS),
            action=str(value.get("action") or "skipped"),
            reason=str(value.get("reason") or ""),
            output=str(value.get("output") or ""),
            duration_ms=int(value.get("duration_ms") or 0),
        )


def summarize(results: Sequence[FleetResult]) -> dict[str, int]:
    counts = {name: 0 for name in ("total", "report", "planned", "run", "skipped", "error")}
    for result in results:
        counts["total"] += 1
        if result.action in counts:
            counts[result.action] += 1
    return counts


@dataclass(slots=True)
class FleetReport:
    """Serializable results table for a fleet operation."""

    operation: str = STATUS
    dry_run: bool = True
    generated_at: str = ""
    results: list[FleetResult] = field(default_factory=list)
    summary: dict[str, int] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.generated_at:
            self.generated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        if not self.summary:
            self.summary = summarize(self.results)

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2)

    @classmethod
    def from_dict(cls, value: object) -> FleetReport:
        if not isinstance(value, dict):
            return cls()
        results = [
            item
            for raw in value.get("results", [])
            if isinstance(raw, dict) and (item := FleetResult.from_dict(raw)) is not None
        ]
        return cls(
            operation=str(value.get("operation") or STATUS),
            dry_run=bool(value.get("dry_run", True)),
            generated_at=str(value.get("generated_at") or ""),
            results=results,
            summary=summarize(results),
        )


class FleetOperationsService:
    """Plan and optionally execute one operation across many repositories."""

    def __init__(
        self,
        runner: GitRunner | None = None,
        *,
        command_runner: CommandRunner | None = None,
        inspector: Callable[[Path], RepositoryInfo] | None = None,
        max_workers: int = 8,
    ) -> None:
        self._runner = runner or self._default_runner
        self._command_runner = command_runner or self._default_command_runner
        self._inspector = inspector or inspect_repo
        self.max_workers = max(1, min(32, max_workers))

    @staticmethod
    def _default_runner(path: Path, args: tuple[str, ...]) -> str:
        from .git_service import GitService

        return GitService(path).text(*args, timeout=120)

    @staticmethod
    def _default_command_runner(path: Path, args: tuple[str, ...]) -> str:
        """Run a user-supplied command directly, with no implicit shell."""
        try:
            process = subprocess.run(
                args,
                cwd=path,
                text=True,
                capture_output=True,
                timeout=120,
                encoding="utf-8",
                errors="replace",
            )
        except subprocess.SubprocessError as exc:
            raise RuntimeError(f"Could not run {args[0]}: {exc}") from exc
        if process.returncode != 0:
            detail = (process.stderr or process.stdout or "").strip()
            raise RuntimeError(f"{args[0]} failed: {detail or 'exit code ' + str(process.returncode)}")
        return process.stdout.strip()

    def run(
        self,
        operation: str,
        repositories: Iterable[RepositoryInfo | str | Path],
        *,
        dry_run: bool = True,
        branch: str = "",
        argument: str = "",
        refresh_state: bool = True,
    ) -> FleetReport:
        if operation not in OPERATIONS:
            raise ValueError(f"Unsupported fleet operation: {operation}")
        if operation == CHECKOUT:
            branch = branch.strip()
            if not branch:
                raise ValueError("A branch name is required for checkout")
            if not _valid_branch(branch):
                raise ValueError(f"Invalid branch name: {branch}")
        if operation in (EXEC, GREP) and not argument.strip():
            raise ValueError(f"A {'command' if operation == EXEC else 'search pattern'} is required")
        command_args = _command_args(argument) if operation == EXEC else ()
        argument = argument.strip()

        items = list(repositories)
        if not items:
            return FleetReport(operation=operation, dry_run=dry_run)

        workers = min(self.max_workers, len(items))
        results: list[FleetResult | None] = [None] * len(items)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {
                pool.submit(
                    self._run_one,
                    operation,
                    item,
                    dry_run=dry_run,
                    branch=branch.strip(),
                    argument=argument,
                    command_args=command_args,
                    refresh_state=refresh_state and operation not in (STATUS, EXEC, GREP),
                ): index
                for index, item in enumerate(items)
            }
            for future in as_completed(futures):
                index = futures[future]
                try:
                    results[index] = future.result()
                except HANDLED_EXCEPTIONS as exc:
                    item = items[index]
                    path = _path_key(item.path if isinstance(item, RepositoryInfo) else item)
                    results[index] = FleetResult(
                        path=path,
                        name=Path(path).name,
                        operation=operation,
                        action="error",
                        reason=report_error(f"fleet {operation}", exc),
                    )

        ordered = [result for result in results if result is not None]
        return FleetReport(operation=operation, dry_run=dry_run, results=ordered)

    def _run_one(
        self,
        operation: str,
        item: RepositoryInfo | str | Path,
        *,
        dry_run: bool,
        branch: str,
        argument: str,
        command_args: tuple[str, ...],
        refresh_state: bool,
    ) -> FleetResult:
        path = _path_key(item.path if isinstance(item, RepositoryInfo) else item)
        name = getattr(item, "name", "") or Path(path).name
        info = None if operation in (EXEC, GREP) else self._state(item, path, refresh_state)
        decision, reason, args = self._decide(
            operation,
            info,
            branch,
            dry_run,
            argument=argument,
            command_args=command_args,
        )
        result = FleetResult(
            path=path,
            name=name,
            operation=operation,
            action=decision,
            reason=reason,
        )
        if decision != "run":
            return result

        started = time.monotonic()
        runner = self._command_runner if operation == EXEC else self._runner
        try:
            result.output = runner(Path(path), args).strip()
        except HANDLED_EXCEPTIONS as exc:
            if operation == GREP and isinstance(exc, GitCommandError) and exc.result.returncode == 1:
                result.action = "run"
                result.reason = "No matches"
            else:
                result.action = "error"
                result.reason = str(exc)
        result.duration_ms = int((time.monotonic() - started) * 1000)
        return result

    def _state(
        self,
        item: RepositoryInfo | str | Path,
        path: str,
        refresh_state: bool,
    ) -> RepositoryInfo:
        if not refresh_state and isinstance(item, RepositoryInfo):
            return item
        try:
            return self._inspector(Path(path))
        except HANDLED_EXCEPTIONS as exc:
            invalid = RepositoryInfo(path=Path(path), name=Path(path).name)
            invalid.valid = False
            invalid.error = str(exc)
            return invalid

    @staticmethod
    def _decide(
        operation: str,
        info: RepositoryInfo | None,
        branch: str,
        dry_run: bool,
        *,
        argument: str,
        command_args: tuple[str, ...],
    ) -> tuple[str, str, tuple[str, ...]]:
        if operation == GREP:
            command: tuple[str, ...] = ("grep", "-n", "-I", "-e", argument, "--")
            return (
                ("planned", f"Planned: search tracked files for {argument}", command)
                if dry_run
                else ("run", "Search complete", command)
            )
        if operation == EXEC:
            return (
                ("planned", f"Planned: {argument}", command_args)
                if dry_run
                else ("run", "Command completed", command_args)
            )
        if info is None or not info.valid:
            return "skipped", info.error if info else "Repository is unavailable", ()
        if operation == STATUS:
            return "report", info.summary, ()
        if operation == FETCH:
            command = ("fetch", "--all", "--prune")
            return (
                ("planned", "Fetch is read-only", command)
                if dry_run
                else ("run", "Fetched remotes", command)
            )

        if operation in (PULL, PUSH):
            if info.changed:
                return "skipped", f"Skipped: {info.changed} uncommitted change(s)", ()
            if not info.upstream:
                return "skipped", "Skipped: no upstream branch", ()
            if info.ahead is None or info.behind is None:
                return "skipped", "Skipped: ahead/behind state is unknown", ()
            if operation == PULL:
                if info.ahead and info.behind:
                    return "skipped", "Skipped: branch is divergent", ()
                if not info.behind:
                    return "skipped", "Already up to date", ()
                command = ("pull", "--ff-only")
            else:
                if info.behind:
                    return "skipped", "Skipped: branch is behind the remote", ()
                if not info.ahead:
                    return "skipped", "Already pushed", ()
                command = ("push",)
            return (
                ("planned", "Planned: safe to run", command)
                if dry_run
                else ("run", "Completed", command)
            )

        if operation == CHECKOUT:
            if info.changed:
                return "skipped", f"Skipped: {info.changed} uncommitted change(s)", ()
            command = ("checkout", "-b", branch)
            return (
                ("planned", f"Planned: create branch {branch}", command)
                if dry_run
                else ("run", f"Created branch {branch}", command)
            )
        return "skipped", f"Unsupported operation: {operation}", ()


__all__ = [
    "CHECKOUT",
    "EXEC",
    "FETCH",
    "GREP",
    "OPERATIONS",
    "PULL",
    "PUSH",
    "STATUS",
    "FleetOperationsService",
    "FleetReport",
    "FleetResult",
    "summarize",
]
