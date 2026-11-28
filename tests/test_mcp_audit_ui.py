"""MCP activity window and audit shell event wiring."""

from __future__ import annotations

import json
import time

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


def test_command_registry_exposes_mcp_audit():
    from github_command_center.ui.command_registry import get

    command = get("mcp-audit")
    assert command is not None
    assert command.label == "MCP activity"
    assert command.capability == "none"
    assert command.resolve().__name__ == "McpAuditCenter"


def test_app_runs_audit_read_off_thread(tmp_path, monkeypatch):
    _tk, app = _temp_app(tmp_path, monkeypatch)
    calls = []
    try:
        app.run_mcp_audit_read(
            lambda: "audited",
            on_done=lambda report, error: calls.append((report, error)),
        )
        assert _wait_for(lambda: bool(calls), app)
        assert calls == [("audited", None)]
    finally:
        app.destroy()


def test_audit_window_loads_shows_detail_exports_and_clears(tmp_path, monkeypatch):
    from github_command_center.services.mcp_audit_service import McpAuditService
    from github_command_center.ui.mcp_audit import McpAuditCenter

    service = McpAuditService(tmp_path / "audit.jsonl")
    service.record(
        tool="gccc_fleet_grep",
        arguments={"pattern": "needle", "approval_token": "SECRET"},
        outcome="ok",
        approval="not_required",
        error="",
        duration_ms=4,
        client="Codex",
    )
    _tk, app = _temp_app(tmp_path, monkeypatch)
    app.mcp_audit = service
    center = McpAuditCenter(app)
    try:
        assert _wait_for(lambda: center.report is not None, app)
        assert center.report.total == 1
        values = [center.tree.item(item, "values") for item in center.tree.get_children()]
        assert values[0][2] == "gccc_fleet_grep"
        assert values[0][3] == "ok"
        assert values[0][4] == "not_required"
        assert values[0][1] == "Codex"
        assert "approval_token" not in values[0][6]

        center.tree.selection_set(center.tree.get_children()[0])
        center._show_detail()
        assert "gccc_fleet_grep" in center.detail.get()
        assert "needle" in center.detail.get()

        target = tmp_path / "audit-export.json"
        monkeypatch.setattr(
            "github_command_center.ui.mcp_audit.filedialog.asksaveasfilename",
            lambda **_kwargs: str(target),
        )
        center._export()
        document = json.loads(target.read_text(encoding="utf-8"))
        assert document["entries"][0]["tool"] == "gccc_fleet_grep"

        monkeypatch.setattr(
            "github_command_center.ui.mcp_audit.messagebox.askyesno",
            lambda *_args, **_kwargs: True,
        )
        center._clear()
        assert _wait_for(lambda: center.report is not None and center.report.total == 0, app)
        assert center.tree.get_children() == ()
    finally:
        center.destroy()
        app.destroy()
