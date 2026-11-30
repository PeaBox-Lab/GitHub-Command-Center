"""Regression coverage for the developer-focused color themes."""

from __future__ import annotations

import pytest

from github_command_center.ui.styles import (
    CORPORATE_PALETTES,
    DARK_THEMES,
    THEME_LABELS,
    THEME_ORDER,
)


REQUIRED_KEYS = {
    "bg",
    "nav_bg",
    "nav_card",
    "nav_hover",
    "nav_text",
    "nav_muted",
    "nav_active_fg",
    "header_accent",
    "card_bg",
    "card_border",
    "text",
    "muted",
    "accent",
    "accent_active",
    "success",
    "warning",
    "error",
}


def test_all_built_in_themes_are_complete_and_distinct():
    assert THEME_ORDER == ("light", "dark", "midnight", "high_contrast")
    assert set(THEME_ORDER) == set(CORPORATE_PALETTES) == set(THEME_LABELS)
    for name in THEME_ORDER:
        palette = CORPORATE_PALETTES[name]
        assert REQUIRED_KEYS <= set(palette)
        assert all(value.startswith("#") and len(value) == 7 for value in palette.values())
    signatures = {tuple(sorted(palette.items())) for palette in CORPORATE_PALETTES.values()}
    assert len(signatures) == len(THEME_ORDER)


def test_dark_theme_set_includes_high_contrast():
    assert DARK_THEMES == {"dark", "midnight", "high_contrast"}
    assert CORPORATE_PALETTES["high_contrast"]["bg"] == "#000000"
    assert CORPORATE_PALETTES["high_contrast"]["text"] == "#ffffff"


def test_shell_cycles_and_persists_theme(tmp_path, monkeypatch):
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
        assert app.theme.get_mode() == "light"
        assert "Light" in app.theme_button.cget("text")

        mode = app.cycle_theme()
        assert mode == "dark"
        assert app.prefs["theme_mode"] == "dark"
        assert "Dark" in app.theme_button.cget("text")
        assert app._nav_buttons["home"].cget("bg") == app.theme.palette["accent"]
        assert app.nav.cget("bg") == app.theme.palette["nav_bg"]

        for _ in range(2):
            app.cycle_theme()
        assert app.theme.get_mode() == "high_contrast"
        assert app._nav_buttons["home"].cget("fg") == "#000000"
        assert app.nav.cget("bg") == "#000000"

        app.cycle_theme()
        assert app.theme.get_mode() == "light"
    finally:
        app.destroy()


def test_shell_repaints_cached_view_root_after_theme_change(tmp_path, monkeypatch):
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
        app.show_view("home")
        view = app._views["home"][1]
        assert view.root.cget("bg") == CORPORATE_PALETTES["light"]["bg"]

        app.cycle_theme()

        assert view.root.cget("bg") == app.theme.palette["bg"]
    finally:
        app.destroy()


def test_legacy_windows_follow_shell_theme(tmp_path, monkeypatch):
    tk = pytest.importorskip("tkinter")
    from github_command_center.services.preferences_service import PreferencesService
    from github_command_center.ui import shell
    from github_command_center.ui.styles import apply_modern_style

    class TempPreferences(PreferencesService):
        def __init__(self):
            super().__init__(tmp_path / "prefs.json")

    monkeypatch.setattr(shell, "PreferencesService", TempPreferences)
    try:
        app = shell.CommandCenterApp(auto_onboard=False)
    except tk.TclError as exc:
        pytest.skip(f"Tk is not available: {exc}")
    legacy = tk.Toplevel(app)
    try:
        app.withdraw()
        app.cycle_theme()
        style = apply_modern_style(legacy)
        assert style.lookup("TButton", "background") == app.theme.palette["card_bg"]
    finally:
        legacy.destroy()
        app.destroy()
