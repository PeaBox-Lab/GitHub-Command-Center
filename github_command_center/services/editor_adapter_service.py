"""Local-first editor task adapters for VS Code, Cursor and JetBrains.

Generate VS Code-compatible ``tasks.json`` entries or JetBrains Shell Script
run configurations that call the headless GCC CLI for read-only or dry-run
reports. Existing configuration is preserved by strict-JSON safe merge for VS
Code/Cursor and by never-overwrite merge for JetBrains XML. Nothing is
launched, no forge is contacted and no credential is read. Applying an adapter
is a local file operation behind a reviewed plan.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from xml.etree import ElementTree as ET

from ..core.error_boundary import HANDLED_EXCEPTIONS

VSCODE = "vscode"
CURSOR = "cursor"
JETBRAINS = "jetbrains"

# Cursor is a VS Code fork and reads the same workspace tasks file. Keeping a
# separate adapter name makes the surface discoverable without inventing a
# second, non-existent tasks format. JetBrains uses one XML file per run
# configuration under .idea/runConfigurations.
ADAPTERS: dict[str, Path] = {
    VSCODE: Path(".vscode") / "tasks.json",
    CURSOR: Path(".vscode") / "tasks.json",
    JETBRAINS: Path(".idea") / "runConfigurations",
}

# JetBrains Shell Script configurations hold a command string. Only fixed,
# simple tokens from GCC_TASKS are emitted; no user path or shell metacharacter
# is interpolated. This keeps the generated command equivalent to an argv list.
SAFE_ARGUMENT = re.compile(r"^[A-Za-z0-9._:/=+-]+$")
XML_ERRORS = HANDLED_EXCEPTIONS + (ET.ParseError,)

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


def jetbrains_file_name(task: EditorTask) -> str:
    """Return a stable, portable run-configuration file name for one task."""
    stem = re.sub(r"[^A-Za-z0-9]+", "_", task.label).strip("_")
    return f"{stem}.xml"


def jetbrains_script(task: EditorTask) -> str:
    """Render an argv-only command string, refusing shell-shaped tokens."""
    for part in task.command:
        if not SAFE_ARGUMENT.fullmatch(part):
            raise ValueError(f"Unsafe JetBrains command token: {part!r}")
    return " ".join(task.command)


def jetbrains_xml(task: EditorTask) -> str:
    """Render one shared Shell Script run configuration (no auto-run hooks)."""
    root = ET.Element("component", {"name": "ProjectRunConfigurationManager"})
    configuration = ET.SubElement(
        root,
        "configuration",
        {"default": "false", "name": task.label, "type": "ShConfigurationType"},
    )
    options = (
        ("SCRIPT_TEXT", jetbrains_script(task)),
        ("INDEPENDENT_SCRIPT_PATH", "true"),
        ("INDEPENDENT_SCRIPT_WORKING_DIRECTORY", "true"),
        ("SCRIPT_WORKING_DIRECTORY", "$PROJECT_DIR$"),
        ("INDEPENDENT_INTERPRETER_PATH", "false"),
        ("EXECUTE_IN_TERMINAL", "true"),
        ("EXECUTE_SCRIPT_FILE", "false"),
    )
    for name, value in options:
        ET.SubElement(configuration, "option", {"name": name, "value": value})
    ET.SubElement(configuration, "envs")
    ET.SubElement(configuration, "method", {"v": "2"})
    ET.indent(root, space="  ")
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode") + "\n"


def jetbrains_matches(path: Path, task: EditorTask) -> bool:
    """Return True only for an existing, semantically identical GCC config."""
    try:
        root = ET.parse(path).getroot()
    except XML_ERRORS:
        return False
    if root.tag != "component" or root.get("name") != "ProjectRunConfigurationManager":
        return False
    configurations = [child for child in root if child.tag == "configuration"]
    if len(configurations) != 1:
        return False
    configuration = configurations[0]
    if configuration.get("name") != task.label or configuration.get("type") != "ShConfigurationType":
        return False
    values = {
        option.get("name", ""): option.get("value", "")
        for option in configuration
        if option.tag == "option"
    }
    return values.get("SCRIPT_TEXT", "") == jetbrains_script(task)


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
    files: tuple[tuple[str, str], ...] = ()
    payload: str = ""
    existing: bool = False

    def to_dict(self) -> dict:
        value = asdict(self)
        value["tasks"] = [task.to_dict() for task in self.tasks]
        value["files"] = [{"path": path, "content": content} for path, content in self.files]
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

        if name == JETBRAINS:
            return self._plan_jetbrains(name, repo, destination, tasks)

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

    def _plan_jetbrains(
        self,
        name: str,
        repo: Path,
        destination: Path,
        tasks: list[EditorTask],
    ) -> EditorAdapterPlan:
        """Plan one XML run configuration per task, never overwriting user XML."""
        additions: list[EditorTask] = []
        files: list[tuple[str, str]] = []
        warnings: list[str] = []
        existing_files = sorted(path.name for path in destination.glob("*.xml")) if destination.is_dir() else []

        for task in tasks:
            file_name = jetbrains_file_name(task)
            path = destination / file_name
            if path.exists() and jetbrains_matches(path, task):
                continue
            if path.exists():
                warnings.append(
                    f"Kept existing JetBrains configuration '{file_name}'; it differs from the reviewed GCC task."
                )
                continue
            additions.append(task)
            files.append((file_name, jetbrains_xml(task)))

        if additions:
            action = "merge" if existing_files else "create"
            reason = f"Add {len(additions)} reviewed GCC run configuration(s); existing IDE settings are preserved."
        else:
            action = "unchanged"
            reason = "All reviewed GCC run configurations are already present; nothing will be written."

        return EditorAdapterPlan(
            editor=name,
            repository=str(repo),
            destination=str(destination),
            action=action,
            reason=reason,
            allowed=True,
            tasks=tuple(additions),
            warnings=tuple(warnings),
            files=tuple(files),
            existing=bool(existing_files),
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
        if plan.editor == JETBRAINS:
            destination.mkdir(parents=True, exist_ok=True)
            for relative, content in plan.files:
                target = destination / relative
                temporary = target.with_suffix(target.suffix + ".tmp")
                temporary.write_text(content, encoding="utf-8")
                temporary.replace(target)
            return EditorAdapterResult(
                editor=plan.editor,
                destination=str(destination),
                action=plan.action,
                reason=f"Wrote {len(plan.files)} reviewed GCC run configuration(s) to {destination}",
                ok=True,
                tasks_added=len(plan.tasks),
                warnings=plan.warnings,
            )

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
    if plan.files:
        lines.append("Files to add:")
        lines.extend(f"  {path}" for path, _content in plan.files)
    lines.extend(f"WARNING: {item}" for item in plan.warnings)
    lines.extend(f"ERROR: {item}" for item in plan.errors)
    return lines


__all__ = [
    "ADAPTERS",
    "CLI",
    "CURSOR",
    "GCC_TASKS",
    "JETBRAINS",
    "LABEL_PREFIX",
    "TASK_VERSION",
    "VSCODE",
    "EditorAdapterPlan",
    "EditorAdapterResult",
    "EditorAdapterService",
    "EditorTask",
    "jetbrains_file_name",
    "jetbrains_matches",
    "jetbrains_script",
    "jetbrains_xml",
    "render_plan_lines",
]
