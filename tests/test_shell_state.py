"""Regression tests for shell state that must stay a preferences dict."""

from __future__ import annotations

import subprocess

import pytest


def test_launch_and_favorite_keep_prefs_dict_and_sidebar_works(tmp_path, monkeypatch):
    tk = pytest.importorskip("tkinter")
    from github_command_center.services.preferences_service import PreferencesService
    from github_command_center.ui import shell

    class TempPreferences(PreferencesService):
        def __init__(self):
            super().__init__(tmp_path / "prefs.json")

    monkeypatch.setattr(shell, "PreferencesService", TempPreferences)
    try:
        app = shell.CommandCenterApp(auto_onboard=False)
    except tk.TclError as exc:  # no display on CI
        pytest.skip(f"Tk is not available: {exc}")
    try:
        app.withdraw()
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
        app.open_repository(str(repo), refresh_view=False)
        app.update_idletasks()

        # remember_command() and toggle_favorite() return lists. Storing those
        # lists in self.prefs used to crash every later sidebar render.
        app.launch("smart-sync")
        assert isinstance(app.prefs, dict)
        assert app.prefs["recents"][0] == "smart-sync"

        app.toggle_favorite("smart-sync")
        assert isinstance(app.prefs, dict)
        assert "smart-sync" in app.prefs["favorites"]
        assert any("Smart sync" in child.cget("text") for child in app.favorites_frame.winfo_children())

        wanted = {"⌂   Home", "✎   Changes", "◷   History", "⑂   Branches", "⇅   Sync", "◉   Forge", "⌘   Tools"}
        buttons = []
        stack = [app]
        while stack:
            widget = stack.pop()
            stack.extend(widget.winfo_children())
            if isinstance(widget, tk.Button) and widget.cget("text") in wanted:
                buttons.append(widget)
        assert len(buttons) == 7
        for button in buttons:
            button.invoke()
            app.update_idletasks()
            label = button.cget("text").split()[-1]
            assert app._current_view == label.lower()
            assert label in app.title()
    finally:
        app.destroy()
