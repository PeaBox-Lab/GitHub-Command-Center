"""Local-first editor task adapters for VS Code and Cursor.

Generate VS Code-compatible ``tasks.json`` entries that call the headless GCC
CLI for read-only or dry-run reports. Existing configuration is preserved by
strict-JSON safe merge; JSONC/commented files are refused instead of being
rewritten. Nothing is launched, no forge is contacted and no credential is
read. Applying an adapter is a local file operation behind a reviewed plan.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from ..core.error_boundary import HANDLED_EXCEPTIONS

VSCODE = "vscode"
CURSOR = "cursor"

# Cursor is a VS Code fork and reads the same workspace tasks file. Keeping a
# separate adapter name makes the surface discoverable without inventing a
# second, non-existent tasks format.
ADAPTERS: dict[str, Path] = {
    VSCODE: Path(".vscode") / "tasks.json",
    CURSOR: Path(".vscode") / "tasks.json",
}

TASK_VERSION = "2.0.0"
LABEL_PREFIX = "GCC: "
CLI = "gccc"


@dataclass(frozen=True, slots=True)
class EditorTask:
    """One argv-only, read-only or dry-run editor task."""

    label: str
    command: tuple[str, ...]
    detail: str = ""

    def to_dict(self) -> dict:
        """Render the VS Code ``process`` task shape (no shell is implied)."""
        return {
            "label": self.label,
            "type": "process",
            "command": self.command[0],
            "args": list(self.command[1:]),
            "problemMatcher": [],
            "detail": self.detail,
        }


# Every generated task maps to a shared CLI report. None of these commands
# applies a plan, contacts a remote, opens a forge or launches an agent.
GCC_TASKS: tuple[EditorTask, ...] = (
    EditorTask(f"{LABEL_PREFIX}Status", (CLI, "status"), "Local portfolio and Git status"),
    EditorTask(f"{LABEL_PREFIX}Where", (CLI, "where"), "Configured roots and discovered repositories"),
    EditorTask(f"{LABEL_PREFIX}Doctor", (CLI, "doctor"), "Local-only health checks"),
    EditorTask(f"{LABEL_PREFIX}Agents", (CLI, "agents", "scan"), "Detect local agent instruction files"),
    EditorTask(f"{LABEL_PREFIX}Plugins", (CLI, "plugins", "list"), "Browse the offline plugin catalog"),
    EditorTask(f"{LABEL_PREFIX}Audit", (CLI, "audit"), "Review the local MCP tool-call log"),
    EditorTask(
        f"{LABEL_PREFIX}Sync fetch (dry run)",
        (CLI, "sync", "fetch"),
        "Plan a safe fetch; no remote is contacted",
    ),
)


@dataclass(frozen=True, slots=True)
class EditorAdapterPlan:
    editor: str
    repository: str
    destination: str
    action: str  # create | merge | unchanged | blocked
    reason: str
    allowed: bool
    tasks: tuple[EditorTask, ...]
    errors: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    payload: str = ""
    existing: bool = False

    def to_dict(self) -> dict:
        value = asdict(self)
        value["tasks"] = [task.to_dict() for task in self.tasks]
        return value


@dataclass(frozen=True, slots=True)
class EditorAdapterResult:
    editor: str
    destination: str
    action: str
    reason: str
    ok: bool
    tasks_added: int = 0
    warnings: tuple[str, ...] = ()

    def to_dict(self) -> dict:
        return asdict(self)


class EditorAdapterService:
    """Plan and write editor tasks by safe merge, never by blind overwrite."""

    @staticmethod
    def tasks() -> tuple[EditorTask, ...]:
        return GCC_TASKS

    @staticmethod
    def target_path(editor: str, repository: str | Path) -> Path:
        name = editor.strip().casefold()
        if name not in ADAPTERS:
            raise ValueError(f"Unsupported editor adapter: {editor}")
        return Path(repository).expanduser() / ADAPTERS[name]

    def plan(self, editor: str, repository: str | Path) -> EditorAdapterPlan:
        name = editor.strip().casefold()
        if name not in ADAPTERS:
            raise ValueError(f"Unsupported editor adapter: {editor}")
        repo = Path(repository).expanduser()
        destination = repo / ADAPTERS[name]
        errors: list[str] = []
        if not repo.is_dir():
            errors.append("Target repository folder does not exist.")
        elif not (repo / ".git").exists():
            errors.append("Target folder has no .git entry.")

        tasks = list(GCC_TASKS)
        if errors:
            return EditorAdapterPlan(
                editor=name,
                repository=str(repo),
                destination=str(destination),
                action="blocked",
                reason="Blocked: " + "; ".join(errors),
                allowed=False,
                tasks=tuple(tasks),
                errors=tuple(errors),
            )

        existing_doc: dict = {}
        warnings: list[str] = []
        if destination.exists():
            try:
                value = json.loads(destination.read_text(encoding="utf-8"))
            except HANDLED_EXCEPTIONS as exc:
                errors.append(
                    "Existing tasks.json is not strict JSON (JSONC comments, trailing commas and "
                    f"unquoted keys are not supported; move it aside and retry): {exc}"
                )
                return EditorAdapterPlan(
                    editor=name,
                    repository=str(repo),
                    destination=str(destination),
                    action="blocked",
                    reason="Blocked: " + "; ".join(errors),
                    allowed=False,
                    tasks=tuple(tasks),
                    errors=tuple(errors),
                    existing=True,
                )
            if not isinstance(value, dict):
                errors.append("Existing tasks.json must contain a JSON object.")
                return EditorAdapterPlan(
                    editor=name,
                    repository=str(repo),
                    destination=str(destination),
                    action="blocked",
                    reason="Blocked: " + "; ".join(errors),
                    allowed=False,
                    tasks=tuple(tasks),
                    errors=tuple(errors),
                    existing=True,
                )
            existing_doc = dict(value)
            tasks_value = existing_doc.get("tasks", [])
            if not isinstance(tasks_value, list):
                errors.append("Existing tasks.json has a 'tasks' key that is not an array.")
                return EditorAdapterPlan(
                    editor=name,
                    repository=str(repo),
                    destination=str(destination),
                    action="blocked",
                    reason="Blocked: " + "; ".join(errors),
                    allowed=False,
                    tasks=tuple(tasks),
                    errors=tuple(errors),
                    existing=True,
                )
            existing_tasks = list(tasks_value)
        else:
            existing_tasks = []

        additions: list[EditorTask] = []
        by_label: dict[str, dict] = {
            str(item.get("label", "")): item for item in existing_tasks if isinstance(item, dict)
        }
        for task in tasks:
            previous = by_label.get(task.label)
            if previous is None:
                additions.append(task)
                continue
            previous_command = (str(previous.get("command", "")), *(str(arg) for arg in previous.get("args", ())))
            if previous_command == task.command:
                continue
            warnings.append(f"Kept existing task '{task.label}' with a different command; it was not changed.")

        if additions:
            merged = dict(existing_doc)
            merged["version"] = existing_doc.get("version", TASK_VERSION)
            merged["tasks"] = [*existing_tasks, *(task.to_dict() for task in additions)]
            action = "merge" if existing_doc else "create"
            reason = f"Add {len(additions)} reviewed GCC task(s); existing editor settings are preserved."
        else:
            merged = dict(existing_doc)
            merged["version"] = existing_doc.get("version", TASK_VERSION)
            merged["tasks"] = existing_tasks
            action = "unchanged"
            reason = "All reviewed GCC tasks are already present; nothing will be written."

        return EditorAdapterPlan(
            editor=name,
            repository=str(repo),
            destination=str(destination),
            action=action,
            reason=reason,
            allowed=True,
            tasks=tuple(additions),
            warnings=tuple(warnings),
            payload=json.dumps(merged, indent=2, ensure_ascii=False) + "\n",
            existing=bool(existing_doc),
        )

    def apply(self, plan: EditorAdapterPlan) -> EditorAdapterResult:
        if not plan.allowed:
            return EditorAdapterResult(
                editor=plan.editor,
                destination=plan.destination,
                action="blocked",
                reason=plan.reason,
                ok=False,
                warnings=plan.warnings,
            )
        if plan.action == "unchanged":
            return EditorAdapterResult(
                editor=plan.editor,
                destination=plan.destination,
                action="unchanged",
                reason=plan.reason,
                ok=True,
                tasks_added=0,
                warnings=plan.warnings,
            )
        destination = Path(plan.destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_suffix(destination.suffix + ".tmp")
        temporary.write_text(plan.payload, encoding="utf-8")
        temporary.replace(destination)
        return EditorAdapterResult(
            editor=plan.editor,
            destination=str(destination),
            action=plan.action,
            reason=f"Wrote {len(plan.tasks)} reviewed GCC task(s) to {destination.name}",
            ok=True,
            tasks_added=len(plan.tasks),
            warnings=plan.warnings,
        )


def render_plan_lines(plan: EditorAdapterPlan) -> list[str]:
    """Shared readable dry-run lines for the CLI and terminal dashboard."""
    lines = [f"{plan.editor} tasks for {plan.repository} -> {plan.destination} ({plan.action})", plan.reason]
    if plan.tasks:
        lines.append("Tasks to add:")
        lines.extend(f"  {task.label}: {' '.join(task.command)}" for task in plan.tasks)
    lines.extend(f"WARNING: {item}" for item in plan.warnings)
    lines.extend(f"ERROR: {item}" for item in plan.errors)
    return lines


__all__ = [
    "ADAPTERS",
    "CLI",
    "CURSOR",
    "GCC_TASKS",
    "LABEL_PREFIX",
    "TASK_VERSION",
    "VSCODE",
    "EditorAdapterPlan",
    "EditorAdapterResult",
    "EditorAdapterService",
    "EditorTask",
    "render_plan_lines",
]
