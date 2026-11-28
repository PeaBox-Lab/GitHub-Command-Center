"""Agent readiness window and shell event wiring."""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest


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


def test_command_registry_exposes_agent_readiness():
    from github_command_center.ui.command_registry import get

    command = get("agent-readiness")
    assert command is not None
    assert command.label == "Agent readiness"
    assert command.capability == "none"
    assert command.resolve().__name__ == "AgentReadinessCenter"


def test_app_runs_agent_scan_off_thread(tmp_path, monkeypatch):
    _tk, app = _temp_app(tmp_path, monkeypatch)
    calls = []
    try:
        app.run_agent_scan(
            lambda: "scanned",
            on_done=lambda report, error: calls.append((report, error)),
        )
        assert _wait_for(lambda: bool(calls), app)
        assert calls == [("scanned", None)]
    finally:
        app.destroy()


def test_agent_readiness_window_scans_and_exports(tmp_path, monkeypatch):
    from github_command_center.services.workspace_discovery import inspect_repo
    from github_command_center.ui.agent_readiness import AgentReadinessCenter

    repo = tmp_path / "workspace" / "demo"
    repo.mkdir(parents=True)
    (repo / "AGENTS.md").write_text("instructions", encoding="utf-8")

    _tk, app = _temp_app(tmp_path, monkeypatch)
    app.repo = str(repo)
    app.repositories = [inspect_repo(repo)]
    center = AgentReadinessCenter(app)
    try:
        center._scan()
        assert _wait_for(lambda: center.report is not None, app)
        assert center.report.enabled_count == 1
        values = [center.tree.item(item, "values") for item in center.tree.get_children()]
        assert values[0][0] == "demo"
        assert values[0][1] == "yes"
        assert "AGENTS.md" in values[0][3]
        assert center.summary.get() == "1 of 1 repositories agent-enabled (Agents 1)"

        target = tmp_path / "report.json"
        monkeypatch.setattr(
            "github_command_center.ui.agent_readiness.filedialog.asksaveasfilename",
            lambda **_kwargs: str(target),
        )
        center._export()
        document = json.loads(target.read_text(encoding="utf-8"))
        assert document["repositories"][0]["agents"] == ["Agents"]
        assert Path(target).exists()
    finally:
        center.destroy()
        app.destroy()
