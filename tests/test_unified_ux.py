"""Behavioral regressions for the unified, Git-friendly shell UX."""

from __future__ import annotations

import subprocess
import sys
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
        return tk, shell.CommandCenterApp(auto_onboard=False)
    except tk.TclError as exc:
        pytest.skip(f"Tk is not available: {exc}")


def _make_repo(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    for args in (
        ["git", "init", "-q", "-b", "main"],
        ["git", "config", "user.name", "Test"],
        ["git", "config", "user.email", "test@example.com"],
    ):
        subprocess.run(args, cwd=repo, check=True, capture_output=True)
    (repo / "README.md").write_text("hello\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-qm", "initial"], cwd=repo, check=True, capture_output=True)
    return repo


def test_tools_view_has_an_empty_state(tmp_path, monkeypatch):
    _tk, app = _temp_app(tmp_path, monkeypatch)
    try:
        app.withdraw()
        app.show_view("tools")
        view = app._views["tools"][1]
        view.query.set("no-such-tool-xyz")
        view._load()
        assert "__empty__" in view.list.get_children()
        assert view._selected() is None
    finally:
        app.destroy()


def test_changes_keeps_message_unless_that_commit_finished(tmp_path, monkeypatch):
    _tk, app = _temp_app(tmp_path, monkeypatch)
    try:
        app.withdraw()
        app.open_repository(str(_make_repo(tmp_path)), refresh_view=False)
        app.show_view("changes")
        view = app._views["changes"][1]

        view.message.insert("1.0", "fix: keep my words")
        view.refresh()
        assert view.message.get("1.0", "end-1c") == "fix: keep my words"

        app._git_completion_for_refresh = ("commit", "-m")
        view.refresh()
        assert view.message.get("1.0", "end-1c") == ""

        view.message.insert("1.0", "second thought")
        app._git_completion_for_refresh = None
        view.refresh()
        assert view.message.get("1.0", "end-1c") == "second thought"
    finally:
        app.destroy()


def test_repo_tools_are_not_launched_without_a_repository(tmp_path, monkeypatch):
    _tk, app = _temp_app(tmp_path, monkeypatch)
    try:
        app.withdraw()
        monkeypatch.setattr("github_command_center.ui.shell.messagebox.askyesno", lambda *a, **k: False)

        class FakeCommand:
            id = "fake-repo-tool"
            label = "Review changes"
            capability = "repo"

            def available(self):
                return True

        app.launch(FakeCommand())
        assert app.prefs.get("recents", []) == []
    finally:
        app.destroy()


def test_external_commands_report_failures_instead_of_faking_output(tmp_path, monkeypatch):
    from github_command_center.ui.shell import CommandCenterApp

    dummy = SimpleNamespace(repo=None)
    with pytest.raises(RuntimeError, match="boom"):
        CommandCenterApp.external(
            dummy,
            sys.executable,
            "-c",
            "import sys; sys.stderr.write('boom'); sys.exit(2)",
        )


def test_git_status_and_remote_labels_are_readable():
    from github_command_center.ui.views.base import git_status_label, git_status_tone
    from github_command_center.ui.views.sync import _redact

    assert git_status_label("??") == "Untracked"
    assert git_status_label("M ") == "Staged · Modified"
    assert git_status_label(" M") == "Modified"
    assert git_status_tone("M ") == "staged"
    assert git_status_tone(" M") == "worktree"
    assert git_status_tone("UU") == "conflict"
    assert _redact("https://user:secret@host/repo.git") == "https://***@host/repo.git"
