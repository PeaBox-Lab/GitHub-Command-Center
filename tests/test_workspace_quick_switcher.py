"""The unified shell must expose workspace profiles without a new nav view."""

from __future__ import annotations

import os
import subprocess

import pytest

from github_command_center.services.workspace_health_service import WorkspaceOpenPlan
from github_command_center.services.workspace_profile_service import WorkspaceProfile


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
    subprocess.run(["git", "branch", "feature"], cwd=repo, check=True, capture_output=True)
    return repo


def _temp_app(tmp_path, monkeypatch):
    tk = pytest.importorskip("tkinter")
    from github_command_center.services.preferences_service import PreferencesService
    from github_command_center.services.workspace_profile_service import WorkspaceProfileService
    from github_command_center.ui import shell

    class TempPreferences(PreferencesService):
        def __init__(self):
            super().__init__(tmp_path / "prefs.json")

    class TempProfiles(WorkspaceProfileService):
        def __init__(self, config_dir=None):
            super().__init__(config_dir or tmp_path / "profiles")

    monkeypatch.setattr(shell, "PreferencesService", TempPreferences)
    monkeypatch.setattr(shell, "WorkspaceProfileService", TempProfiles)
    try:
        app = shell.CommandCenterApp(auto_onboard=False)
    except tk.TclError as exc:  # no display on CI
        pytest.skip(f"Tk is not available: {exc}")
    return tk, app


def _menu_labels(app):
    return [
        app._profile_menu.entrycget(i, "label")
        for i in range(app._profile_menu.index("end") + 1)
        if app._profile_menu.type(i) == "command"
    ]


def test_profile_menu_lists_saved_workspaces(tmp_path, monkeypatch):
    _tk, app = _temp_app(tmp_path, monkeypatch)
    try:
        app.withdraw()
        profile = WorkspaceProfile("Demo", str(_make_repo(tmp_path)), "feature", "local context")
        app.profiles.upsert(profile)
        app._render_profile_menu()
        labels = [
            app._profile_menu.entrycget(i, "label")
            for i in range(app._profile_menu.index("end") + 1)
            if app._profile_menu.type(i) == "command"
        ]
        assert any("Demo" in label for label in labels)
        assert any("Save current workspace" in label for label in labels)
    finally:
        app.destroy()


def test_opening_profile_switches_repo_and_branch(tmp_path, monkeypatch):
    _tk, app = _temp_app(tmp_path, monkeypatch)
    try:
        app.withdraw()
        repo = _make_repo(tmp_path)
        profile = WorkspaceProfile("Demo", str(repo), "feature", "")
        app.profiles.upsert(profile)
        calls = []
        monkeypatch.setattr(app, "run_git", lambda *args: calls.append(args))
        monkeypatch.setattr(app, "discover", lambda *args, **kwargs: None)

        app.open_profile(profile)

        assert app.repo == str(repo)
        assert app._current_view == "home"
        assert calls == [("switch", "feature")]
        assert "Demo" in app._profile_label.get()
    finally:
        app.destroy()


def test_missing_branch_profile_opens_repo_without_switching(tmp_path, monkeypatch):
    _tk, app = _temp_app(tmp_path, monkeypatch)
    try:
        app.withdraw()
        repo = _make_repo(tmp_path)
        profile = WorkspaceProfile("Broken branch", str(repo), "does-not-exist", "")
        app.profiles.upsert(profile)
        calls = []
        monkeypatch.setattr(app, "run_git", lambda *args: calls.append(args))
        monkeypatch.setattr(app, "discover", lambda *args, **kwargs: None)
        monkeypatch.setattr(
            "github_command_center.ui.shell.messagebox.askyesno",
            lambda *args, **kwargs: True,
        )

        app.open_profile(profile)

        assert app.repo == str(repo)
        assert calls == []
        assert "branch not switched" in app._status.get()
    finally:
        app.destroy()


def test_active_profile_matches_equivalent_path(tmp_path, monkeypatch):
    _tk, app = _temp_app(tmp_path, monkeypatch)
    try:
        app.withdraw()
        repo = _make_repo(tmp_path)
        profile = WorkspaceProfile("Demo", str(repo), "feature", "")
        app.profiles.upsert(profile)
        app.repo = f"{repo}{os.sep}."
        app._render_profile_menu()
        assert app._profile_for_current_repo() == profile
        assert "Demo" in app._profile_label.get()
    finally:
        app.destroy()


def test_manager_close_refreshes_quick_menu(tmp_path, monkeypatch):
    tk, app = _temp_app(tmp_path, monkeypatch)
    dummy = tk.Toplevel(app)
    dummy.withdraw()
    try:
        monkeypatch.setattr(app, "launch", lambda _spec: dummy)
        app.profiles.upsert(WorkspaceProfile("Before", "/before"))
        app._render_profile_menu()
        assert "From manager" not in _menu_labels(app)

        assert app.open_profile_manager() is dummy
        app.profiles.upsert(WorkspaceProfile("From manager", "/repo"))
        dummy.destroy()
        app.update()

        assert any("From manager" in label for label in _menu_labels(app))
    finally:
        app.destroy()


def test_manager_reuses_the_shell_profile_store(tmp_path, monkeypatch):
    from github_command_center.centers.workspace_profiles import WorkspaceProfileCenter

    tk, app = _temp_app(tmp_path, monkeypatch)
    manager = WorkspaceProfileCenter(app, app.repo)
    try:
        app.withdraw()
        manager.withdraw()
        assert manager.service is app.profiles

        manager.service.upsert(WorkspaceProfile("Shared store", "/shared"))
        app._render_profile_menu()

        assert any("Shared store" in label for label in _menu_labels(app))
        assert app.profiles.path == manager.service.path
    finally:
        manager.destroy()
        app.destroy()


def test_manager_open_uses_the_shared_safety_plan(tmp_path, monkeypatch):
    from github_command_center.centers import workspace_profiles as profile_center

    tk, app = _temp_app(tmp_path, monkeypatch)
    manager = profile_center.WorkspaceProfileCenter(app, app.repo)
    try:
        app.withdraw()
        manager.withdraw()
        profile = WorkspaceProfile("Blocked", str(_make_repo(tmp_path)), "feature", "")
        manager.rows = [profile]
        manager.tree.insert(
            "",
            "end",
            iid="0",
            values=(profile.name, profile.repository, profile.branch, profile.note, "Not checked"),
        )
        manager.tree.selection_set("0")
        seen: list = []
        plan = WorkspaceOpenPlan(False, False, "blocked by shared plan")
        monkeypatch.setattr(
            manager.health, "open_plan", lambda item: seen.append(item) or plan
        )
        monkeypatch.setattr(
            profile_center.messagebox,
            "showerror",
            lambda *args, **kwargs: seen.append("error"),
        )

        def forbidden(*_args, **_kwargs):
            raise AssertionError("manager must not run git or open a window for a blocked plan")

        monkeypatch.setattr(profile_center, "git", forbidden)
        manager.open_selected()

        assert seen[0] == profile
        assert "error" in seen
    finally:
        manager.destroy()
        app.destroy()
