"""Phase 1 regression coverage for guided setup and the portfolio dashboard."""

from __future__ import annotations

import subprocess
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


def _make_repo(root, name="demo"):
    repo = root / name
    repo.mkdir(parents=True, exist_ok=True)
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


def _wait_for(predicate, app, seconds=3):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        app.update()
        if predicate():
            return True
        time.sleep(0.02)
    return bool(predicate())


def test_onboarding_scan_and_finish_persist_workspace(tmp_path, monkeypatch):
    _tk, app = _temp_app(tmp_path, monkeypatch)
    try:
        _wait_for(lambda: app.portfolio.snapshot.local.status != "pending", app)
        workspace = tmp_path / "workspace"
        repo = _make_repo(workspace)

        assert app._needs_onboarding() is True
        dialog = app.open_onboarding()
        assert dialog.title() == "Set up your workspace"
        dialog.root_var.set(str(workspace))
        dialog._scan()

        assert _wait_for(lambda: bool(dialog._repositories), app)
        assert dialog._selected_path() == str(repo.resolve())
        dialog._finish()

        assert app.prefs["workspace_roots"] == [str(workspace.resolve())]
        assert app.prefs["last_repo"] == str(repo.resolve())
        assert app.prefs["onboarding_complete"] is True
        assert app.prefs["onboarding_version"] == 1
        assert any(item.key == str(repo.resolve()) for item in app.portfolio.snapshot.items)
        assert app._needs_onboarding() is False
        assert not dialog.winfo_exists()
    finally:
        app.destroy()


def test_home_shows_setup_banner_then_portfolio_rows(tmp_path, monkeypatch):
    _tk, app = _temp_app(tmp_path, monkeypatch)
    try:
        _wait_for(lambda: app.portfolio.snapshot.local.status != "pending", app)
        repo = _make_repo(tmp_path)
        app.show_view("home")
        view = app._views["home"][1]

        def texts(widget):
            result = []
            for child in widget.winfo_children():
                if hasattr(child, "cget"):
                    try:
                        result.append(str(child.cget("text")))
                    except _tk.TclError:
                        pass
                result.extend(texts(child))
            return result

        assert any("New here?" in text for text in texts(view.root))

        app.prefs = app._preferences.update(
            onboarding_complete=True, workspace_roots=[str(tmp_path)]
        )
        app.repo = str(repo)
        app.repositories = [app.current_repo()]
        app.portfolio.adopt_discovered(app.repositories, [str(tmp_path)])
        view.refresh()

        assert not any("New here?" in text for text in texts(view.root))
        rows = view._portfolio_rows()
        assert len(rows) == 1
        assert rows[0][1] == repo.name
        assert rows[0][2] == "Ready"
        assert rows[0][3] == "main"
        assert rows[0][4] == "not loaded"
        assert "Load forge status" in texts(view.root)
    finally:
        app.destroy()


def test_home_loads_forge_status_only_on_request(tmp_path, monkeypatch):
    tk, app = _temp_app(tmp_path, monkeypatch)
    try:
        from github_command_center.providers.base import ProviderInfo

        _wait_for(lambda: app.portfolio.snapshot.local.status != "pending", app)
        repo = _make_repo(tmp_path)
        app.prefs = app._preferences.update(workspace_roots=[str(tmp_path)])
        app.repo = str(repo)
        app.repositories = [app.current_repo()]
        app.portfolio.adopt_discovered(app.repositories, [str(tmp_path)])
        calls: list[str] = []

        class FakeProvider:
            info = ProviderInfo(
                id="github",
                name="GitHub",
                kind="forge",
                capabilities=("pull_requests", "actions"),
            )

            def pull_requests(self, limit=25):
                calls.append("pull_requests")
                return [
                    {
                        "number": 3,
                        "title": "Review me",
                        "state": "open",
                        "author": {"login": "dev"},
                        "url": "https://example.test/pr/3",
                        "reviewRequests": [{"login": "you"}],
                    }
                ]

            def workflows(self, limit=10):
                calls.append("workflows")
                return [
                    {
                        "displayTitle": "CI",
                        "status": "completed",
                        "conclusion": "failure",
                        "url": "https://example.test/run/1",
                    }
                ]

        provider = FakeProvider()
        app.providers = type(
            "Registry",
            (),
            {"available_forges": lambda self: (provider,)},
        )()
        app.show_view("home")
        view = app._views["home"][1]
        assert calls == []

        view._load_forge()
        assert _wait_for(
            lambda: app.portfolio.snapshot.items[0].forge.status == "ok", app
        )
        forge = app.portfolio.snapshot.items[0].forge
        assert calls == ["pull_requests", "workflows"]
        assert forge.review_requested == 1
        assert forge.ci_status == "failed"
        assert view._forge_label(forge) == "PR 1  ·  review 1  ·  CI failed"
        assert isinstance(view._portfolio_tree, tk.Misc)
    finally:
        app.destroy()
