"""Agent attribution window and shell event wiring."""

from __future__ import annotations

import json
import time

import pytest

from .git_fixture import GitFixture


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


def test_command_registry_exposes_agent_attribution():
    from github_command_center.ui.command_registry import get

    command = get("agent-attribution")
    assert command is not None
    assert command.label == "Agent attribution"
    assert command.capability == "none"
    assert command.resolve().__name__ == "AgentAttributionCenter"


def test_app_runs_agent_analysis_off_thread(tmp_path, monkeypatch):
    _tk, app = _temp_app(tmp_path, monkeypatch)
    calls = []
    try:
        app.run_agent_analysis(
            lambda: "analyzed",
            on_done=lambda report, error: calls.append((report, error)),
        )
        assert _wait_for(lambda: bool(calls), app)
        assert calls == [("analyzed", None)]
    finally:
        app.destroy()


def test_agent_attribution_window_analyzes_and_exports(tmp_path, monkeypatch):
    from github_command_center.services.workspace_discovery import RepositoryInfo
    from github_command_center.ui.agent_attribution import AgentAttributionCenter

    fixture = GitFixture()
    try:
        fixture.write("README.md", "hello")
        fixture.commit("initial")
        fixture.write("feature.txt", "feature")
        fixture.run("add", ".")
        fixture.run(
            "commit", "-q", "-m", "agent feature",
            "-m", "Co-authored-by: Claude <noreply@anthropic.com>",
        )

        _tk, app = _temp_app(tmp_path, monkeypatch)
        app.repositories = [RepositoryInfo(path=fixture.path, name="demo")]
        center = AgentAttributionCenter(app)
        try:
            center._analyze()
            assert _wait_for(lambda: center.report is not None, app)
            assert center.report.agent_commits == 1
            values = [center.tree.item(item, "values") for item in center.tree.get_children()]
            assert values[0][0] == "demo"
            assert str(values[0][2]) == "1"
            assert values[0][4] == "Claude Code"
            assert center.summary.get() == (
                "1 of 2 commits agent-authored (50.0%) across 1 repositories"
            )

            target = tmp_path / "attribution.json"
            monkeypatch.setattr(
                "github_command_center.ui.agent_attribution.filedialog.asksaveasfilename",
                lambda **_kwargs: str(target),
            )
            center._export()
            document = json.loads(target.read_text(encoding="utf-8"))
            assert document["repositories"][0]["agents"] == ["Claude Code"]
        finally:
            center.destroy()
            app.destroy()
    finally:
        fixture.close()


def test_agent_attribution_window_reports_invalid_limit(tmp_path, monkeypatch):
    _tk, app = _temp_app(tmp_path, monkeypatch)
    try:
        from github_command_center.ui.agent_attribution import AgentAttributionCenter

        center = AgentAttributionCenter(app)
        try:
            center.limit.set("not-a-number")
            assert center._limit() == 200
            center.limit.set("99999")
            assert center._limit() == 2000
        finally:
            center.destroy()
    finally:
        app.destroy()
