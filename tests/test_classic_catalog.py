"""R3 one-catalog: legacy commands in the modern registry, singleton launches."""

from __future__ import annotations

import pytest

from github_command_center.ui import command_registry as registry


def test_classic_catalog_is_harvested_and_unique():
    classic = [c for c in registry.COMMANDS if c.category == "Classic"]
    assert len(classic) >= 100
    ids = [c.id for c in registry.COMMANDS]
    assert len(ids) == len(set(ids)), "command ids must be unique"
    factories = [c.factory for c in classic]
    assert len(factories) == len(set(factories)), "one spec per classic factory"
    assert all(c.module == "github_command_center.local_git_gui" for c in classic)
    assert "Classic" in registry.categories()


def test_classic_factories_resolve_without_instantiating():
    import github_command_center.local_git_gui as legacy

    classic = [c for c in registry.COMMANDS if c.category == "Classic"]
    missing = [c.factory for c in classic if not callable(getattr(legacy, c.factory, None))]
    assert missing == []


def test_modern_search_finds_classic_commands():
    results = registry.search("bisect")
    assert any(c.category == "Classic" for c in results)
    results = registry.search("mailmap")
    assert results and results[0].category == "Classic"


def test_launch_is_singleton_and_repo_switch_closes_windows(tmp_path, monkeypatch):
    tk = pytest.importorskip("tkinter")
    from github_command_center.services.preferences_service import PreferencesService
    from github_command_center.ui import shell

    class TempPreferences(PreferencesService):
        def __init__(self):
            super().__init__(tmp_path / "prefs.json")

    monkeypatch.setattr(shell, "PreferencesService", TempPreferences)
    monkeypatch.setattr(shell, "discover_repositories", lambda *_a, **_k: [])
    try:
        app = shell.CommandCenterApp(auto_onboard=False)
    except tk.TclError as exc:
        pytest.skip(f"Tk is not available: {exc}")
    try:
        app.withdraw()
        spec = registry.CommandSpec(
            id="fake-classic",
            label="Fake Classic",
            category="Classic",
            keywords="fake",
            module="github_command_center.local_git_gui",
            factory="CommitGraphWindow",
            capability="none",
        )
        created = []

        def factory(parent, repo):
            window = tk.Toplevel(parent)
            created.append(window)
            return window

        monkeypatch.setattr(
            registry.CommandSpec, "resolve", lambda _self: factory
        )
        first = app.launch(spec)
        second = app.launch(spec)
        assert first is not None and first is second
        assert len(created) == 1

        app._close_launch_windows()
        app.update()
        assert not first.winfo_exists()
        assert app._launch_windows == {}
    finally:
        app.destroy()
