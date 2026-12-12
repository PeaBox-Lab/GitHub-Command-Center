"""Shared test fixtures: one Tk app factory and one polling helper.

New tests should use ``gcc_app`` instead of copying the TempPreferences /
discover-stub boilerplate. Existing suites migrate gradually.
"""

from __future__ import annotations

import time

import pytest


def wait_until(predicate, timeout: float = 3.0, interval: float = 0.02) -> bool:
    """Poll ``predicate`` until it is truthy or the deadline passes."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(interval)
    return bool(predicate())


@pytest.fixture
def wait_for():
    return wait_until


@pytest.fixture
def gcc_app(tmp_path, monkeypatch):
    """A withdrawn unified-shell app with temp prefs and inert discovery."""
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
    app.withdraw()
    yield app
    app.destroy()
