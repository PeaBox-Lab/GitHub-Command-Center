"""Editor adapters: argv-only GCC tasks with strict-JSON safe merge."""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

from github_command_center.services.editor_adapter_service import (
    ADAPTERS,
    TASK_VERSION,
    EditorAdapterService,
)

ROOT = Path(__file__).parents[1]


def _repo(tmp_path: Path, name: str = "demo") -> Path:
    repo = tmp_path / name
    (repo / ".git").mkdir(parents=True)
    return repo


def test_generated_tasks_are_read_only_argv_and_apply_nothing():
    tasks = EditorAdapterService.tasks()
    assert [task.label for task in tasks][:3] == [
        "GCC: Status",
        "GCC: Where",
        "GCC: Doctor",
    ]
    for task in tasks:
        rendered = task.to_dict()
        assert rendered["type"] == "process"
        assert rendered["command"] == "gccc"
        assert rendered["problemMatcher"] == []
        assert all(" " not in part for part in rendered["args"])
        assert "--apply" not in rendered["args"]
        assert not {"push", "network", "codex", "gh"} & set(rendered["args"])


def test_plan_is_dry_run_then_apply_writes_strict_json(tmp_path):
    repo = _repo(tmp_path)
    destination = repo / ".vscode" / "tasks.json"
    service = EditorAdapterService()

    plan = service.plan("vscode", repo)
    assert plan.action == "create" and plan.allowed is True
    assert plan.editor == "vscode"
    assert len(plan.tasks) == 7
    assert not destination.exists()

    result = service.apply(plan)
    assert result.ok is True and result.action == "create" and result.tasks_added == 7
    document = json.loads(destination.read_text(encoding="utf-8"))
    assert document["version"] == TASK_VERSION
    assert [task["label"] for task in document["tasks"]] == [task.label for task in EditorAdapterService.tasks()]
    assert document["tasks"][0]["args"] == ["status"]

    second = service.plan("vscode", repo)
    assert second.action == "unchanged" and second.tasks == ()
    assert service.apply(second).action == "unchanged"


def test_cursor_uses_the_vscode_compatible_tasks_file(tmp_path):
    repo = _repo(tmp_path)
    assert ADAPTERS["cursor"] == ADAPTERS["vscode"]
    plan = EditorAdapterService().plan("cursor", repo)
    assert plan.editor == "cursor"
    assert plan.destination == str(repo / ".vscode" / "tasks.json")


def test_existing_config_is_merged_without_losing_settings(tmp_path):
    repo = _repo(tmp_path)
    destination = repo / ".vscode" / "tasks.json"
    destination.parent.mkdir(parents=True)
    original = {
        "version": "2.0.0",
        "inputs": [{"id": "branch", "type": "promptString", "description": "Branch"}],
        "tasks": [
            {
                "label": "Project: build",
                "type": "shell",
                "command": "python -m build",
            }
        ],
    }
    destination.write_text(json.dumps(original, indent=2), encoding="utf-8")

    plan = EditorAdapterService().plan("vscode", repo)
    assert plan.action == "merge" and plan.allowed is True
    assert plan.existing is True
    result = EditorAdapterService().apply(plan)
    assert result.ok is True and result.tasks_added == 7

    merged = json.loads(destination.read_text(encoding="utf-8"))
    assert merged["inputs"] == original["inputs"]
    assert merged["version"] == original["version"]
    assert merged["tasks"][0] == original["tasks"][0]
    assert len(merged["tasks"]) == 8


def test_conflicting_gcc_label_is_kept_and_reported(tmp_path):
    repo = _repo(tmp_path)
    destination = repo / ".vscode" / "tasks.json"
    destination.parent.mkdir(parents=True)
    existing = {
        "version": "2.0.0",
        "tasks": [
            {
                "label": "GCC: Status",
                "type": "process",
                "command": "gccc",
                "args": ["where"],
            }
        ],
    }
    destination.write_text(json.dumps(existing), encoding="utf-8")

    plan = EditorAdapterService().plan("vscode", repo)
    assert plan.allowed is True
    assert any("GCC: Status" in warning for warning in plan.warnings)
    assert [task.label for task in plan.tasks] == [task.label for task in EditorAdapterService.tasks() if task.label != "GCC: Status"]

    EditorAdapterService().apply(plan)
    merged = json.loads(destination.read_text(encoding="utf-8"))
    assert merged["tasks"][0]["args"] == ["where"]
    assert sum(1 for task in merged["tasks"] if task["label"] == "GCC: Status") == 1


def test_jsonc_file_is_refused_without_overwriting(tmp_path):
    repo = _repo(tmp_path)
    destination = repo / ".vscode" / "tasks.json"
    destination.parent.mkdir(parents=True)
    jsonc = '{\n  // user comments are valid JSONC\n  "version": "2.0.0",\n  "tasks": [],\n}\n'
    destination.write_text(jsonc, encoding="utf-8")

    plan = EditorAdapterService().plan("vscode", repo)
    assert plan.allowed is False and plan.action == "blocked"
    assert any("strict JSON" in error for error in plan.errors)

    result = EditorAdapterService().apply(plan)
    assert result.ok is False and result.action == "blocked"
    assert destination.read_text(encoding="utf-8") == jsonc


def test_invalid_target_and_unsupported_editor_are_typed_errors(tmp_path):
    service = EditorAdapterService()
    plan = service.plan("vscode", tmp_path / "missing")
    assert plan.allowed is False and any("does not exist" in error for error in plan.errors)

    plain = tmp_path / "plain"
    plain.mkdir()
    no_git = service.plan("vscode", plain)
    assert no_git.allowed is False and any(".git" in error for error in no_git.errors)

    with pytest.raises(ValueError, match="Unsupported editor adapter"):
        service.plan("notepad", tmp_path)


def test_editor_service_has_no_process_or_network_surface():
    tree = ast.parse((ROOT / "github_command_center" / "services" / "editor_adapter_service.py").read_text(encoding="utf-8"))
    imports = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.add(node.module.split(".")[0])
    assert not {"subprocess", "requests", "urllib", "socket", "webbrowser"} & imports
