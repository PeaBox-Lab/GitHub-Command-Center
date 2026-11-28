"""Task workspace window and shell event wiring."""

from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path

import pytest


def _git_repo(path, name):
    path.mkdir(parents=True, exist_ok=True)
    for args in (
        ["git", "init", "-q", "-b", "main"],
        ["git", "config", "user.name", "Test"],
        ["git", "config", "user.email", "test@example.com"],
    ):
        subprocess.run(args, cwd=path, check=True, capture_output=True)
    (path / "README.md").write_text(name + "\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-qm", "initial"], cwd=path, check=True, capture_output=True)
    return path


def _temp_app(tmp_path, monkeypatch):
    tk = pytest.importorskip("tkinter")
    from github_command_center.services.preferences_service import PreferencesService
    from github_command_center.ui import shell

    class TempPreferences(PreferencesService):
        def __init__(self):
            super().__init__(tmp_path / "prefs.json")

    monkeypatch.setattr(shell, "PreferencesService", TempPreferences)
    try:
        app = shell.CommandCenterApp(auto_onboard=False)
    except tk.TclError as exc:
        pytest.skip(f"Tk is not available: {exc}")
    app.withdraw()
    return tk, app


def _wait_for(predicate, app, seconds=5):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        app.update()
        if predicate():
            return True
        time.sleep(0.02)
    return bool(predicate())


def test_command_registry_exposes_task_workspaces():
    from github_command_center.ui.command_registry import get

    command = get("task-workspaces")
    assert command is not None
    assert command.label == "Task workspaces"
    assert command.capability == "none"
    assert command.resolve().__name__ == "TaskWorkspacesCenter"


def test_app_runs_task_workspace_action_off_thread(tmp_path, monkeypatch):
    _tk, app = _temp_app(tmp_path, monkeypatch)
    calls = []
    try:
        app.run_task_workspace(
            lambda: "done",
            on_done=lambda result, error: calls.append((result, error)),
        )
        assert _wait_for(lambda: bool(calls), app)
        assert calls == [("done", None)]
    finally:
        app.destroy()


def test_task_workspace_window_plans_and_creates(tmp_path, monkeypatch):
    from github_command_center.services.workspace_discovery import inspect_repo
    from github_command_center.ui.task_workspaces import TaskWorkspacesCenter

    _tk, app = _temp_app(tmp_path, monkeypatch)
    repo = _git_repo(tmp_path / "workspace" / "demo", "demo")
    app.repo = str(repo)
    app.repositories = [inspect_repo(repo)]
    app.prefs = app._preferences.update(confirm_destructive=False)
    center = TaskWorkspacesCenter(app)
    try:
        center.task.set("Focus")
        center.root_dir.set(str(tmp_path))
        center.refresh()

        center._plan()
        assert _wait_for(lambda: center.plan is not None, app)
        assert center.plan.slug == "focus"
        assert center.plan.repositories[0].action == "planned"

        center._create()
        assert _wait_for(lambda: center.report is not None, app)
        assert center.report.summary["created"] == 1
        document = json.loads(Path(center.report.workspace_file).read_text(encoding="utf-8"))
        assert document["folders"] == [{"path": "demo"}]
    finally:
        center.destroy()
        app.destroy()
