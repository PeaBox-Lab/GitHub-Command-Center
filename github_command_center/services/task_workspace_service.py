"""Dry-run-first task workspaces built from isolated local Git worktrees.

A task workspace gives one piece of work a dedicated branch in every selected
repository, then writes a ``.code-workspace`` file that opens all successful
worktrees together. Dirty or divergent sources are skipped with a reason. No
network or forge call is involved.
"""

from __future__ import annotations

import json
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterable

from ..core.error_boundary import HANDLED_EXCEPTIONS
from .workspace_discovery import RepositoryInfo, inspect_repo

GitRunner = Callable[[Path, tuple[str, ...]], str]
Inspector = Callable[[Path], RepositoryInfo]


def valid_branch(value: str) -> bool:
    """Reject ref names Git could interpret as an option or invalid syntax."""
    if not value or value.startswith("-") or ".." in value or "@{" in value:
        return False
    if value.endswith(".lock") or any(char.isspace() for char in value):
        return False
    return all(char.isalnum() or char in "._/-" for char in value)


def slugify(value: str) -> str:
    text = re.sub(r"[^A-Za-z0-9._-]+", "-", value.strip()).strip("-._")
    return text.casefold()


@dataclass(slots=True)
class TaskRepoPlan:
    source: str
    target: str
    branch: str
    name: str
    action: str = "planned"  # planned | skipped
    reason: str = ""


@dataclass(slots=True)
class TaskWorkspacePlan:
    task: str
    slug: str
    root: str
    branch_prefix: str
    base: str
    workspace_file: str
    repositories: list[TaskRepoPlan] = field(default_factory=list)

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2)


@dataclass(slots=True)
class TaskWorkspaceResult:
    source: str
    target: str
    branch: str
    name: str
    action: str  # created | skipped | error
    reason: str = ""
    output: str = ""
    duration_ms: int = 0


@dataclass(slots=True)
class TaskWorkspaceReport:
    task: str
    slug: str
    root: str
    workspace_file: str = ""
    dry_run: bool = True
    generated_at: str = ""
    results: list[TaskWorkspaceResult] = field(default_factory=list)
    summary: dict[str, int] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.generated_at:
            self.generated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        if not self.summary:
            self.summary = self.summarize(self.results)

    @staticmethod
    def summarize(results: list[TaskWorkspaceResult]) -> dict[str, int]:
        counts = {name: 0 for name in ("total", "created", "skipped", "error")}
        for result in results:
            counts["total"] += 1
            if result.action in counts:
                counts[result.action] += 1
        return counts

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2)


class TaskWorkspaceService:
    def __init__(
        self,
        runner: GitRunner | None = None,
        *,
        inspector: Inspector | None = None,
        max_workers: int = 8,
    ) -> None:
        self._runner = runner or self._default_runner
        self._inspector = inspector or inspect_repo
        self.max_workers = max(1, min(32, max_workers))

    @staticmethod
    def _default_runner(path: Path, args: tuple[str, ...]) -> str:
        from .git_service import GitService

        return GitService(path).text(*args, timeout=120)

    @staticmethod
    def _skip_reason(info: RepositoryInfo) -> str:
        if not info.valid:
            return f"Unavailable: {info.error or 'source could not be inspected'}"
        if info.changed:
            return f"Source has {info.changed} uncommitted change(s)"
        if info.ahead and info.behind:
            return "Source branch is divergent"
        return ""

    def _settings(
        self, task: str, root: str, branch_prefix: str, base: str
    ) -> tuple[str, str, str, str]:
        slug = slugify(task)
        if not slug:
            raise ValueError("A task name with letters or numbers is required")
        parent = Path(root).expanduser().resolve()
        if not parent.is_dir():
            raise ValueError("Choose an existing parent folder for task workspaces")
        prefix = branch_prefix.strip().strip("/")
        if prefix and not valid_branch(prefix):
            raise ValueError(f"Invalid branch prefix: {branch_prefix}")
        base_ref = base.strip() or "HEAD"
        if not valid_branch(base_ref):
            raise ValueError(f"Invalid starting point: {base_ref}")
        branch = f"{prefix}/{slug}" if prefix else slug
        if not valid_branch(branch):
            raise ValueError(f"Invalid task branch: {branch}")
        workspace = parent / slug / f"{slug}.code-workspace"
        return slug, str(parent), branch, str(workspace)

    def plan(
        self,
        repositories: Iterable[RepositoryInfo | str | Path],
        task: str,
        root: str,
        *,
        branch_prefix: str = "task/",
        base: str = "HEAD",
    ) -> TaskWorkspacePlan:
        slug, parent, branch, workspace = self._settings(task, root, branch_prefix, base)
        items = list(repositories)
        plan = TaskWorkspacePlan(
            task=task.strip(),
            slug=slug,
            root=parent,
            branch_prefix=branch_prefix.strip().strip("/"),
            base=base.strip() or "HEAD",
            workspace_file=workspace,
        )
        if not items:
            return plan

        task_dir = Path(parent) / slug
        used: dict[str, int] = {}
        assignments: list[tuple[RepositoryInfo | str | Path, Path, str]] = []
        for index, item in enumerate(items):
            raw_path = item if isinstance(item, (str, Path)) else item.path
            name = item.name if isinstance(item, RepositoryInfo) else Path(raw_path).name
            target_name = self._unique_name(name, used, index)
            assignments.append((item, task_dir / target_name, name))
        with ThreadPoolExecutor(max_workers=self.max_workers) as pool:
            futures = [
                pool.submit(self._plan_one, item, target, branch, name)
                for item, target, name in assignments
            ]
            plans = [future.result() for future in as_completed(futures)]
        plan.repositories = sorted(plans, key=lambda item: item.source.casefold())
        return plan

    def _plan_one(
        self,
        item: RepositoryInfo | str | Path,
        target: Path,
        branch: str,
        name: str,
    ) -> TaskRepoPlan:
        source = Path(item if isinstance(item, (str, Path)) else item.path)
        source = source.expanduser().resolve()
        plan = TaskRepoPlan(
            source=str(source),
            target=str(target),
            branch=branch,
            name=name,
        )
        info = self._inspector(source)
        reason = self._skip_reason(info)
        if not reason:
            reason = self._conflict_reason(source, branch, target)
        if reason:
            plan.action = "skipped"
            plan.reason = reason
        return plan

    @staticmethod
    def _unique_name(name: str, used: dict[str, int], index: int) -> str:
        base = re.sub(r"[^A-Za-z0-9._-]+", "-", name.strip()).strip("-._") or f"repo-{index}"
        count = used.get(base.casefold(), 0) + 1
        used[base.casefold()] = count
        return base if count == 1 else f"{base}-{count}"

    def _conflict_reason(self, source: Path, branch: str, target: Path) -> str:
        if target.exists():
            return "Task worktree path already exists"
        try:
            branches = self._runner(
                source,
                ("for-each-ref", "--format=%(refname:short)", f"refs/heads/{branch}"),
            ).splitlines()
            if any(line.strip() == branch for line in branches):
                return f"Branch '{branch}' already exists"
            worktrees = self._runner(source, ("worktree", "list", "--porcelain"))
        except HANDLED_EXCEPTIONS as exc:
            return f"Could not inspect worktrees: {exc}"
        checked_out = f"branch refs/heads/{branch}"
        if any(line.strip() == checked_out for line in worktrees.splitlines()):
            return f"Branch '{branch}' is already checked out"
        return ""

    def create(self, plan: TaskWorkspacePlan) -> TaskWorkspaceReport:
        report = TaskWorkspaceReport(
            task=plan.task,
            slug=plan.slug,
            root=plan.root,
            dry_run=False,
        )
        ready = [item for item in plan.repositories if item.action == "planned"]
        if not ready:
            report.results = [
                TaskWorkspaceResult(
                    source=item.source,
                    target=item.target,
                    branch=item.branch,
                    name=item.name,
                    action="skipped",
                    reason=item.reason,
                )
                for item in plan.repositories
            ]
            report.summary = TaskWorkspaceReport.summarize(report.results)
            return report

        Path(plan.root, plan.slug).mkdir(parents=True, exist_ok=True)
        with ThreadPoolExecutor(max_workers=self.max_workers) as pool:
            futures = {
                pool.submit(self._create_one, item, plan.base): item for item in ready
            }
            created = [future.result() for future in as_completed(futures)]
        skipped = [
            TaskWorkspaceResult(
                source=item.source,
                target=item.target,
                branch=item.branch,
                name=item.name,
                action="skipped",
                reason=item.reason,
            )
            for item in plan.repositories
            if item.action == "skipped"
        ]
        report.results = sorted((*created, *skipped), key=lambda item: item.source.casefold())
        report.summary = TaskWorkspaceReport.summarize(report.results)
        successful = [item for item in created if item.action == "created"]
        if successful:
            self.write_workspace(plan.workspace_file, successful)
            report.workspace_file = plan.workspace_file
        return report

    def _create_one(self, item: TaskRepoPlan, base: str) -> TaskWorkspaceResult:
        started = time.monotonic()
        result = TaskWorkspaceResult(
            source=item.source,
            target=item.target,
            branch=item.branch,
            name=item.name,
            action="error",
        )
        try:
            result.output = self._runner(
                Path(item.source),
                ("worktree", "add", "-b", item.branch, item.target, base),
            ).strip()
            result.action = "created"
            result.reason = f"Created {item.branch}"
        except HANDLED_EXCEPTIONS as exc:
            result.reason = str(exc)
        result.duration_ms = int((time.monotonic() - started) * 1000)
        return result

    @staticmethod
    def write_workspace(target: str | Path, results: Iterable[TaskWorkspaceResult]) -> Path:
        destination = Path(target)
        base = destination.parent.resolve()
        folders: list[dict[str, str]] = []
        for result in results:
            path = Path(result.target).expanduser().resolve()
            try:
                relative = path.relative_to(base)
            except ValueError:
                relative = path
            folders.append({"path": relative.as_posix()})
        destination.parent.mkdir(parents=True, exist_ok=True)
        document = {"folders": folders, "settings": {}}
        destination.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
        return destination


__all__ = [
    "TaskRepoPlan",
    "TaskWorkspacePlan",
    "TaskWorkspaceReport",
    "TaskWorkspaceResult",
    "TaskWorkspaceService",
    "slugify",
    "valid_branch",
]
