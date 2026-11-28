"""Agent session window, local source management and shell event wiring."""

from __future__ import annotations

import json
import time
from pathlib import Path
from types import SimpleNamespace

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


def test_command_registry_exposes_agent_sessions():
    from github_command_center.ui.command_registry import get

    command = get("agent-sessions")
    assert command is not None
    assert command.label == "Agent sessions"
    assert command.capability == "none"
    assert command.resolve().__name__ == "AgentSessionsCenter"


def test_app_runs_agent_session_scan_off_thread(tmp_path, monkeypatch):
    _tk, app = _temp_app(tmp_path, monkeypatch)
    calls = []
    try:
        app.run_agent_session_scan(
            lambda: "scanned",
            on_done=lambda report, error: calls.append((report, error)),
        )
        assert _wait_for(lambda: bool(calls), app)
        assert calls == [("scanned", None)]
    finally:
        app.destroy()


def test_session_window_scans_shows_detail_and_exports(tmp_path, monkeypatch):
    from github_command_center.services.agent_session_service import (
        AgentSessionService,
        AgentSessionSource,
    )
    from github_command_center.ui.agent_sessions import AgentSessionsCenter

    home = tmp_path / "home"
    repo = tmp_path / "workspace" / "demo"
    repo.mkdir(parents=True)
    logs = home / ".codex" / "sessions"
    logs.mkdir(parents=True)
    (logs / "run.jsonl").write_text(
        "\n".join(
            [
                json.dumps({"type": "session_meta", "id": "run-1", "cwd": str(repo)}),
                json.dumps({"type": "user_message", "message": "Polish docs", "timestamp": "2026-11-28T11:00:00Z"}),
                json.dumps({"type": "assistant", "message": "token=abcdefgh123456"}),
            ]
        ),
        encoding="utf-8",
    )

    _tk, app = _temp_app(tmp_path, monkeypatch)
    app.repositories = [SimpleNamespace(path=repo, name="demo")]
    app.agent_sessions = AgentSessionService(
        home=home,
        sources=[AgentSessionSource("Codex", logs, ("**/*.jsonl",), "jsonl", 5)],
    )
    center = AgentSessionsCenter(app)
    try:
        center._scan()
        assert _wait_for(lambda: center.report is not None, app)
        assert len(center.report.sessions) == 1
        values = [center.tree.item(item, "values") for item in center.tree.get_children()]
        assert values[0][0] == "Codex"
        assert values[0][2] == "demo"
        assert values[0][3] == "2026-11-28T11:00:00Z"
        assert values[0][5] == "Polish docs"
        assert "1 recent session(s)" in center.summary.get()

        center.tree.selection_set(center.tree.get_children()[0])
        center._show_detail()
        assert "token=[redacted]" in center.detail.get()

        target = tmp_path / "sessions.json"
        monkeypatch.setattr(
            "github_command_center.ui.agent_sessions.filedialog.asksaveasfilename",
            lambda **_kwargs: str(target),
        )
        center._export()
        document = json.loads(target.read_text(encoding="utf-8"))
        assert document["sessions"][0]["session"] == "run-1"
    finally:
        center.destroy()
        app.destroy()


def test_session_window_adds_and_removes_custom_source(tmp_path, monkeypatch):
    from github_command_center.ui.agent_sessions import AgentSessionsCenter

    custom = tmp_path / "custom"
    custom.mkdir()
    (custom / "run.md").write_text("assistant: done\n", encoding="utf-8")

    _tk, app = _temp_app(tmp_path, monkeypatch)
    center = AgentSessionsCenter(app)
    try:
        monkeypatch.setattr(
            "github_command_center.ui.agent_sessions.filedialog.askdirectory",
            lambda **_kwargs: str(custom),
        )
        center._add_source()
        assert app.prefs["agent_log_roots"] == [str(custom)]
        assert center.service.extra_roots == [str(custom)]

        center._scan()
        assert _wait_for(lambda: center.report is not None, app)
        assert any(
            Path(session.path).parent == custom for session in center.report.sessions
        )

        custom_index = next(
            item
            for item in center.source_tree.get_children()
            if str(center.source_tree.item(item, "values")[0]).startswith("Custom: ")
        )
        center.source_tree.selection_set(custom_index)
        monkeypatch.setattr(
            "github_command_center.ui.agent_sessions.messagebox.askyesno",
            lambda *_args, **_kwargs: True,
        )
        center._remove_source()
        assert app.prefs["agent_log_roots"] == []
        assert center.service.extra_roots == []
    finally:
        center.destroy()
        app.destroy()
