"""The Forge view must never block navigation on a provider network call."""

from __future__ import annotations

import subprocess
import time
from tkinter import ttk

import pytest


@pytest.fixture(autouse=True)
def _isolate_workspace_discovery(monkeypatch):
    """Keep background repository discovery from rebuilding an active Forge view."""
    from github_command_center.ui import shell

    monkeypatch.setattr(shell, "discover_repositories", lambda *_args, **_kwargs: [])


class FakeProvider:
    class Info:
        id = "fake"
        name = "Fake Forge"
        kind = "forge"
        capabilities = (
            "pull_requests", "issues", "my_work", "search", "repository", "repo_list",
            "pr_detail", "pr_files", "issue_detail", "run_detail", "workflow_list",
            "cache_list", "release_detail", "actions", "releases",
        )
        homepage = "https://example.invalid"
        description = "Test provider"

    info = Info()

    def __init__(self):
        self.calls = 0
        self.issue_calls = 0
        self.work_calls = 0
        self.search_calls = 0
        self.search_args = ()
        self.repository_calls = 0
        self.repo_list_calls = 0
        self.detail_calls = 0
        self.detail_args = ()
        self.pr_files_calls = 0
        self.pr_files_args = ()
        self.issue_detail_calls = 0
        self.issue_detail_args = ()
        self.run_detail_calls = 0
        self.run_detail_args = ()
        self.release_detail_calls = 0
        self.release_detail_args = ()
        self.workflow_list_calls = 0
        self.cache_list_calls = 0
        self.action_calls = 0
        self.release_calls = 0

    def available(self):
        return True

    def pull_requests(self, limit=25):
        self.calls += 1
        return [
            {
                "number": 7,
                "title": "Async pull request",
                "state": "open",
                "author": {"login": "tester"},
                "url": "https://example.invalid/pull/7",
            }
        ]

    def issues(self, limit=25):
        self.issue_calls += 1
        return [
            {
                "number": 9,
                "title": "Async issue",
                "state": "open",
                "author": {"login": "tester"},
                "url": "https://example.invalid/issues/9",
            }
        ]

    def my_work(self, limit=25):
        self.work_calls += 1
        return [
            {
                "kind": "Issue",
                "category": "assignees",
                "number": 12,
                "title": "Assigned work",
                "state": "open",
                "author": {"login": "tester"},
                "url": "https://example.invalid/issues/12",
            }
        ]

    def search(self, query, scope="issues", limit=25):
        self.search_calls += 1
        self.search_args = (query, scope, limit)
        return [
            {
                "kind": "Issue",
                "number": 42,
                "title": f"Search hit for {query}",
                "state": "open",
                "repository": "acme/app",
                "author": {"login": "tester"},
                "url": "https://example.invalid/issues/42",
            }
        ]

    def repository(self):
        self.repository_calls += 1
        return [{
            "number": "acme/app", "title": "Sample app", "state": "public",
            "author": "main", "url": "https://example.invalid/acme/app",
        }]

    def repo_list(self, limit=25):
        self.repo_list_calls += 1
        return [{
            "number": "acme/app", "title": "Sample app", "state": "public",
            "author": "Python", "url": "https://example.invalid/acme/app",
        }]

    def pr_detail(self, number):
        self.detail_calls += 1
        self.detail_args = (number,)
        return [
            {
                "kind": "Pull request", "number": number, "title": f"PR {number}",
                "state": "open", "author": {"login": "tester"},
                "url": f"https://example.invalid/pull/{number}",
            },
            {
                "kind": "Check", "number": "", "title": "build", "state": "success",
                "author": "", "url": "https://example.invalid/runs/1",
            },
        ]

    def issue_detail(self, number):
        self.issue_detail_calls += 1
        self.issue_detail_args = (number,)
        return [
            {
                "kind": "Issue", "number": number, "title": f"Issue {number}",
                "state": "open", "author": {"login": "tester"},
                "url": f"https://example.invalid/issues/{number}",
            },
            {
                "kind": "Comment", "number": "", "title": "A comment",
                "state": "2026-01-02", "author": {"login": "peer"},
                "url": "https://example.invalid/issues/34#issuecomment-1",
            },
        ]

    def run_detail(self, number):
        self.run_detail_calls += 1
        self.run_detail_args = (number,)
        return [
            {
                "kind": "Actions run", "number": number, "title": f"Run {number}",
                "state": "success", "author": "push",
                "url": f"https://example.invalid/actions/{number}",
            },
            {
                "kind": "Job", "number": 1, "title": "build", "state": "success",
                "author": "", "url": "https://example.invalid/actions/1",
            },
        ]

    def release_detail(self, tag):
        self.release_detail_calls += 1
        self.release_detail_args = (tag,)
        return [
            {
                "kind": "Release", "number": tag, "title": f"Release {tag}",
                "state": "published", "author": "2026-01-03",
                "url": f"https://example.invalid/releases/tag/{tag}",
            },
            {
                "kind": "Asset", "number": 5, "title": "app.zip", "state": "zip",
                "author": 12, "url": "",
            },
        ]

    def pr_files(self, number):
        self.pr_files_calls += 1
        self.pr_files_args = (number,)
        return [
            {"kind": "File", "number": 1, "title": "src/app.py", "state": "", "author": "", "url": ""},
            {"kind": "File", "number": 2, "title": "tests/test_app.py", "state": "", "author": "", "url": ""},
        ]

    def workflow_list(self, limit=25):
        self.workflow_list_calls += 1
        return [{
            "number": 7, "title": "CI", "state": "active",
            "author": ".github/workflows/ci.yml", "url": "",
        }]

    def cache_list(self, limit=25):
        self.cache_list_calls += 1
        return [{
            "number": 11, "title": "pip-cache", "state": "refs/heads/main",
            "author": "1.5 MB", "url": "",
        }]

    def actions(self, limit=25):
        self.action_calls += 1
        return [{
            "number": 99, "title": "CI", "state": "success", "author": "push",
            "url": "https://example.invalid/actions/99",
        }]

    def releases(self, limit=25):
        self.release_calls += 1
        return [{
            "number": "v2.0.0", "title": "Release 2", "state": "latest",
            "author": "2026-01-01", "url": "",
        }]


class FakeRegistry:
    def __init__(self, provider):
        self.errors: list[str] = []
        self._provider = provider

    def available_forges(self):
        return (self._provider,)

    def forges(self):
        return (self._provider,)


def test_forge_view_loads_pull_requests_without_blocking(tmp_path, monkeypatch):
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

        provider = FakeProvider()
        app.providers = FakeRegistry(provider)
        app.show_view("forge")
        app.update()
        assert provider.calls == 0, "Rendering the Forge view called the network synchronously"

        buttons = [
            child
            for child in app._views["forge"][0].winfo_children()
            if isinstance(child, tk.Button) and "Load pull requests" in str(child.cget("text"))
        ]
        if not buttons:
            # The button lives in a nested frame; walk the whole view.
            stack = [app._views["forge"][0]]
            while stack and not buttons:
                widget = stack.pop()
                stack.extend(widget.winfo_children())
                if isinstance(widget, (tk.Button, ttk.Button)) and "Load pull requests" in str(widget.cget("text")):
                    buttons.append(widget)
        assert buttons, "Load pull requests button not found"
        buttons[0].invoke()

        deadline = time.monotonic() + 3
        values: list[tuple] = []
        while time.monotonic() < deadline:
            app.update()
            view = app._views["forge"][1]
            for child in view.root.winfo_children():
                stack = [child]
                while stack:
                    widget = stack.pop()
                    stack.extend(widget.winfo_children())
                    if hasattr(widget, "get_children") and hasattr(widget, "item"):
                        try:
                            values = [widget.item(item, "values") for item in widget.get_children()]
                        except Exception:  # noqa: BLE001 - several widgets expose item()
                            pass
                        if any("Async pull request" in str(row) for row in values):
                            break
                if any("Async pull request" in str(row) for row in values):
                    break
            if any("Async pull request" in str(row) for row in values):
                break
            time.sleep(0.02)
        assert provider.calls == 1
        assert any("Async pull request" in str(row) for row in values)
    finally:
        app.destroy()


def test_forge_view_loads_issues_and_opens_selected_link(tmp_path, monkeypatch):
    tk = pytest.importorskip("tkinter")
    from github_command_center.services.preferences_service import PreferencesService
    from github_command_center.ui import shell

    class TempPreferences(PreferencesService):
        def __init__(self):
            super().__init__(tmp_path / "prefs.json")

    opened: list[str] = []
    monkeypatch.setattr(shell, "PreferencesService", TempPreferences)
    monkeypatch.setattr(
        "github_command_center.ui.views.forge.webbrowser.open", opened.append
    )
    try:
        app = shell.CommandCenterApp(auto_onboard=False)
    except tk.TclError as exc:
        pytest.skip(f"Tk is not available: {exc}")
    try:
        app.withdraw()
        provider = FakeProvider()
        app.providers = FakeRegistry(provider)
        app.show_view("forge")
        app.update()
        assert provider.issue_calls == 0, "Rendering the Forge view called the issue API"

        buttons = []
        stack = [app._views["forge"][0]]
        while stack:
            widget = stack.pop()
            stack.extend(widget.winfo_children())
            if isinstance(widget, ttk.Button) and str(widget.cget("text")) == "Load issues":
                buttons.append(widget)
        assert buttons, "Load issues button not found"
        buttons[0].invoke()

        view = app._views["forge"][1]
        widget = view._review_widgets["issues"][0]
        values: list[tuple] = []
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            app.update()
            values = [widget.item(item, "values") for item in widget.get_children()]
            if any("Async issue" in str(row) for row in values):
                break
            time.sleep(0.02)
        assert provider.issue_calls == 1
        assert any("Async issue" in str(row) for row in values)

        widget.selection_set(widget.get_children()[0])
        widget._gccc_open_button.invoke()
        assert opened == ["https://example.invalid/issues/9"]
    finally:
        app.destroy()


def test_forge_view_loads_my_work_only_on_request(tmp_path, monkeypatch):
    tk = pytest.importorskip("tkinter")
    from github_command_center.services.preferences_service import PreferencesService
    from github_command_center.ui import shell

    class TempPreferences(PreferencesService):
        def __init__(self):
            super().__init__(tmp_path / "prefs.json")

    opened: list[str] = []
    monkeypatch.setattr(shell, "PreferencesService", TempPreferences)
    monkeypatch.setattr(
        "github_command_center.ui.views.forge.webbrowser.open", opened.append
    )
    try:
        app = shell.CommandCenterApp(auto_onboard=False)
    except tk.TclError as exc:
        pytest.skip(f"Tk is not available: {exc}")
    try:
        app.withdraw()
        provider = FakeProvider()
        app.providers = FakeRegistry(provider)
        app.show_view("forge")
        app.update()
        assert provider.work_calls == 0, "Rendering the Forge view called the work API"

        buttons = []
        stack = [app._views["forge"][0]]
        while stack:
            widget = stack.pop()
            stack.extend(widget.winfo_children())
            if isinstance(widget, ttk.Button) and str(widget.cget("text")) == "Load my work":
                buttons.append(widget)
        assert buttons, "Load my work button not found"
        buttons[0].invoke()

        view = app._views["forge"][1]
        widget = view._review_widgets["my_work"][0]
        values: list[tuple] = []
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            app.update()
            values = [widget.item(item, "values") for item in widget.get_children()]
            if any("Assigned work" in str(row) for row in values):
                break
            time.sleep(0.02)
        assert provider.work_calls == 1
        assert any("Assigned work" in str(row) for row in values)

        widget.selection_set(widget.get_children()[0])
        widget._gccc_open_button.invoke()
        assert opened == ["https://example.invalid/issues/12"]
    finally:
        app.destroy()


def test_forge_view_searches_only_on_request_and_opens_result(tmp_path, monkeypatch):
    tk = pytest.importorskip("tkinter")
    from github_command_center.services.preferences_service import PreferencesService
    from github_command_center.ui import shell

    class TempPreferences(PreferencesService):
        def __init__(self):
            super().__init__(tmp_path / "prefs.json")

    opened: list[str] = []
    monkeypatch.setattr(shell, "PreferencesService", TempPreferences)
    monkeypatch.setattr(
        "github_command_center.ui.views.forge.webbrowser.open", opened.append
    )
    try:
        app = shell.CommandCenterApp(auto_onboard=False)
    except tk.TclError as exc:
        pytest.skip(f"Tk is not available: {exc}")
    try:
        app.withdraw()
        provider = FakeProvider()
        app.providers = FakeRegistry(provider)
        app.show_view("forge")
        app.update()
        assert provider.search_calls == 0, "Rendering the Forge view called search"

        view = app._views["forge"][1]
        widget = view._review_widgets["search"][0]
        widget._gccc_query.delete(0, "end")
        widget._gccc_query.insert(0, "typo")
        widget._gccc_scope.set("Repositories")
        widget._gccc_button.invoke()
        values: list[tuple] = []
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            app.update()
            values = [widget.item(item, "values") for item in widget.get_children()]
            if any("Search hit for typo" in str(row) for row in values):
                break
            time.sleep(0.02)
        assert provider.search_calls == 1
        assert provider.search_args == ("typo", "repos", 25)
        assert any("Search hit for typo" in str(row) for row in values)

        widget.selection_set(widget.get_children()[0])
        widget._gccc_open_button.invoke()
        assert opened == ["https://example.invalid/issues/42"]
    finally:
        app.destroy()


def test_forge_view_loads_new_read_only_panels_on_request(tmp_path, monkeypatch):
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
    try:
        app.withdraw()
        provider = FakeProvider()
        app.providers = FakeRegistry(provider)
        app.show_view("forge")
        app.update()
        assert provider.repository_calls == 0
        assert provider.repo_list_calls == 0
        assert provider.detail_calls == 0
        assert provider.action_calls == 0
        assert provider.release_calls == 0
        assert provider.workflow_list_calls == 0
        assert provider.cache_list_calls == 0

        view = app._views["forge"][1]

        def wait_for(kind, needle):
            widget = view._review_widgets[kind][0]
            deadline = time.monotonic() + 3
            while time.monotonic() < deadline:
                app.update()
                values = [widget.item(item, "values") for item in widget.get_children()]
                if any(needle in str(row) for row in values):
                    return values
                time.sleep(0.02)
            return values

        repo_widget = view._review_widgets["repository"][0]
        repo_widget._gccc_load_button.invoke()
        assert provider.repository_calls == 1
        assert any("Sample app" in str(row) for row in wait_for("repository", "Sample app"))

        view._review_widgets["repo_list"][0]._gccc_load_button.invoke()
        assert provider.repo_list_calls == 1
        assert any("Python" in str(row) for row in wait_for("repo_list", "Python"))

        detail_widget = view._review_widgets["pull_request_detail"][0]
        detail_widget._gccc_number.delete(0, "end")
        detail_widget._gccc_number.insert(0, "12")
        detail_widget._gccc_button.invoke()
        assert provider.detail_args == (12,)
        detail_values = wait_for("pull_request_detail", "build")
        assert any("PR 12" in str(row) for row in detail_values)
        assert any("build" in str(row) for row in detail_values)

        view._review_widgets["actions"][0]._gccc_load_button.invoke()
        assert provider.action_calls == 1
        assert any("CI" in str(row) for row in wait_for("actions", "CI"))

        view._review_widgets["releases"][0]._gccc_load_button.invoke()
        assert provider.release_calls == 1
        assert any("Release 2" in str(row) for row in wait_for("releases", "Release 2"))

        view._review_widgets["workflow_list"][0]._gccc_load_button.invoke()
        assert provider.workflow_list_calls == 1
        assert any("ci.yml" in str(row) for row in wait_for("workflow_list", "ci.yml"))

        view._review_widgets["cache_list"][0]._gccc_load_button.invoke()
        assert provider.cache_list_calls == 1
        assert any("pip-cache" in str(row) for row in wait_for("cache_list", "pip-cache"))

        detail_widget = view._review_widgets["pr_files"][0]
        detail_widget._gccc_number.delete(0, "end")
        detail_widget._gccc_number.insert(0, "12")
        detail_widget._gccc_button.invoke()
        assert provider.pr_files_args == (12,)
        assert any("src/app.py" in str(row) for row in wait_for("pr_files", "src/app.py"))

    finally:
        app.destroy()


def test_discovery_completion_keeps_loaded_forge_panels(tmp_path, monkeypatch):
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
    try:
        app.withdraw()
        provider = FakeProvider()
        app.providers = FakeRegistry(provider)
        app.show_view("forge")
        app.update()
        view = app._views["forge"][1]
        widget = view._review_widgets["repository"][0]
        widget._gccc_load_button.invoke()
        values = []
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            app.update()
            values = [widget.item(item, "values") for item in widget.get_children()]
            if any("Sample app" in str(row) for row in values):
                break
            time.sleep(0.02)
        assert any("Sample app" in str(row) for row in values)

        app._events.put(("discover", [], "", None))
        app._poll_events()
        app.update()

        assert widget.winfo_exists(), "A workspace scan rebuilt the loaded Forge panel"
        assert any(
            "Sample app" in str(widget.item(item, "values"))
            for item in widget.get_children()
        )
    finally:
        app.destroy()


def test_forge_view_loads_issue_detail_only_on_request(tmp_path, monkeypatch):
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
    try:
        app.withdraw()
        provider = FakeProvider()
        app.providers = FakeRegistry(provider)
        app.show_view("forge")
        app.update()
        assert provider.issue_detail_calls == 0, "Rendering the Forge view called issue_detail"

        view = app._views["forge"][1]
        widget = view._review_widgets["issue_detail"][0]
        widget._gccc_number.delete(0, "end")
        widget._gccc_number.insert(0, "34")
        widget._gccc_button.invoke()

        values = []
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            app.update()
            values = [widget.item(item, "values") for item in widget.get_children()]
            if any("A comment" in str(row) for row in values):
                break
            time.sleep(0.02)
        assert provider.issue_detail_args == (34,)
        assert any("Issue 34" in str(row) for row in values)
        assert any("A comment" in str(row) for row in values)
    finally:
        app.destroy()


def test_forge_view_loads_run_detail_only_on_request(tmp_path, monkeypatch):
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
    try:
        app.withdraw()
        provider = FakeProvider()
        app.providers = FakeRegistry(provider)
        app.show_view("forge")
        app.update()
        assert provider.run_detail_calls == 0, "Rendering the Forge view called run_detail"

        view = app._views["forge"][1]
        widget = view._review_widgets["run_detail"][0]
        widget._gccc_number.delete(0, "end")
        widget._gccc_number.insert(0, "998877")
        widget._gccc_button.invoke()

        values = []
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            app.update()
            values = [widget.item(item, "values") for item in widget.get_children()]
            if any("build" in str(row) for row in values):
                break
            time.sleep(0.02)
        assert provider.run_detail_args == (998877,)
        assert any("Run 998877" in str(row) for row in values)
        assert any("build" in str(row) for row in values)
    finally:
        app.destroy()


def test_forge_view_loads_release_detail_only_on_request(tmp_path, monkeypatch):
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
    try:
        app.withdraw()
        provider = FakeProvider()
        app.providers = FakeRegistry(provider)
        app.show_view("forge")
        app.update()
        assert provider.release_detail_calls == 0

        view = app._views["forge"][1]
        widget = view._review_widgets["release_detail"][0]
        widget._gccc_number.delete(0, "end")
        widget._gccc_number.insert(0, "v3.96.0")
        widget._gccc_button.invoke()

        values = []
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            app.update()
            values = [widget.item(item, "values") for item in widget.get_children()]
            if any("app.zip" in str(row) for row in values):
                break
            time.sleep(0.02)
        assert provider.release_detail_args == ("v3.96.0",)
        assert any("Release v3.96.0" in str(row) for row in values)
        assert any("app.zip" in str(row) for row in values)
    finally:
        app.destroy()


def test_forge_view_loads_aggregated_alerts_only_on_request(tmp_path, monkeypatch):
    tk = pytest.importorskip("tkinter")
    from github_command_center.services.preferences_service import PreferencesService
    from github_command_center.ui import shell

    class TempPreferences(PreferencesService):
        def __init__(self):
            super().__init__(tmp_path / "prefs.json")

    class AlertProvider(FakeProvider):
        class Info(FakeProvider.Info):
            capabilities = ("pull_requests", "security")

        info = Info()

        def __init__(self):
            super().__init__()
            self.alert_calls = 0

        def security_alerts(self, limit=25):
            self.alert_calls += 1
            return [
                {
                    "number": 11,
                    "state": "open",
                    "severity": "high",
                    "summary": "Vulnerable dependency",
                    "package": "flask",
                }
            ]

    monkeypatch.setattr(shell, "PreferencesService", TempPreferences)
    try:
        app = shell.CommandCenterApp(auto_onboard=False)
    except tk.TclError as exc:
        pytest.skip(f"Tk is not available: {exc}")
    try:
        app.withdraw()
        provider = AlertProvider()
        app.providers = FakeRegistry(provider)
        app.show_view("forge")
        app.update()
        assert provider.alert_calls == 0, "Rendering the Forge view called a forge API"

        buttons = []
        stack = [app._views["forge"][0]]
        while stack:
            widget = stack.pop()
            stack.extend(widget.winfo_children())
            if isinstance(widget, ttk.Button) and str(widget.cget("text")) == "Load alerts":
                buttons.append(widget)
        assert buttons, "Load alerts button not found"
        buttons[0].invoke()

        deadline = time.monotonic() + 3
        values: list[tuple] = []
        while time.monotonic() < deadline:
            app.update()
            view = app._views["forge"][1]
            widget = getattr(view, "_alerts_tree", None)
            if widget:
                values = [widget.item(item, "values") for item in widget.get_children()]
            if any("Vulnerable dependency" in str(row) for row in values):
                break
            time.sleep(0.02)
        assert provider.alert_calls == 1
        assert any("Vulnerable dependency" in str(row) for row in values), (
            values,
            view._alert_status.get(),
        )
    finally:
        app.destroy()


def test_forge_connection_dialog_saves_without_network(tmp_path, monkeypatch):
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
    try:
        app.withdraw()
        dialog = app.open_forge_connections("gitea")
        assert dialog.provider_var.get() == "Gitea / Forgejo / Codeberg"
        dialog._vars["cli"].set("tea")
        dialog._vars["host"].set("")
        dialog._save()
        assert app.connections.settings("gitea")["cli"] == "tea"
        assert app.providers.forge("gitea").cli == "tea"
        assert not dialog.winfo_exists()
    finally:
        app.destroy()


def test_forge_refresh_preserves_rows_and_typed_inputs(tmp_path, monkeypatch):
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
    try:
        app.withdraw()
        provider = FakeProvider()
        app.providers = FakeRegistry(provider)
        app.show_view("forge")
        app.update()
        view = app._views["forge"][1]

        repo_widget = view._review_widgets["repository"][0]
        repo_widget._gccc_load_button.invoke()
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            app.update()
            values = [repo_widget.item(i, "values") for i in repo_widget.get_children()]
            if any("Sample app" in str(r) for r in values):
                break
            time.sleep(0.02)
        assert any("Sample app" in str(r) for r in values)
        assert provider.repository_calls == 1

        search_widget = view._review_widgets["search"][0]
        search_widget._gccc_query.insert(0, "typo")
        detail_widget = view._review_widgets["pull_request_detail"][0]
        detail_widget._gccc_number.insert(0, "12")

        view.refresh()
        app.update()

        assert provider.repository_calls == 1, "refresh must not refetch loaded rows"
        new_repo = view._review_widgets["repository"][0]
        new_values = [new_repo.item(i, "values") for i in new_repo.get_children()]
        assert any("Sample app" in str(r) for r in new_values)
        assert view._review_widgets["search"][0]._gccc_query.get() == "typo"
        assert view._review_widgets["pull_request_detail"][0]._gccc_number.get() == "12"
    finally:
        app.destroy()
