"""Modern shell: coherent palettes, platform fonts and a scrollable Forge."""

from __future__ import annotations

import pytest

from github_command_center.ui.styles import (
    CORPORATE_PALETTES,
    FONT_FAMILY,
    ui_font,
)


def test_accent_matches_header_accent_in_every_theme():
    for name, palette in CORPORATE_PALETTES.items():
        assert palette["accent"] == palette["header_accent"], name


def test_ui_font_uses_platform_family_and_semibold_variant():
    assert FONT_FAMILY
    regular = ui_font(10)
    semibold = ui_font(10, semibold=True)
    assert regular[0] == FONT_FAMILY
    assert semibold != regular
    assert ui_font(12)[1] == 12


def test_forge_view_is_scrollable_and_header_is_decluttered(tmp_path, monkeypatch):
    tk = pytest.importorskip("tkinter")
    from tkinter import ttk

    from github_command_center.services.preferences_service import PreferencesService
    from github_command_center.ui import shell

    class TempPreferences(PreferencesService):
        def __init__(self):
            super().__init__(tmp_path / "prefs.json")

    monkeypatch.setattr(shell, "PreferencesService", TempPreferences)
    monkeypatch.setattr(
        shell, "discover_repositories", lambda *_args, **_kwargs: []
    )
    try:
        app = shell.CommandCenterApp(auto_onboard=False)
    except tk.TclError as exc:
        pytest.skip(f"Tk is not available: {exc}")
    try:
        app.withdraw()
        app.show_view("forge")
        app.update()
        view = app._views["forge"][1]
        assert view._forge_canvas.winfo_exists()
        assert view._forge_scrollbar.winfo_exists()
        labels = []

        def walk(widget):
            for child in widget.winfo_children():
                if isinstance(child, ttk.Button):
                    labels.append(str(child.cget("text")))
                walk(child)

        walk(app)
        assert any("Commands" in label and "Ctrl+K" in label for label in labels)
        assert "? Help" not in labels
        assert "Help" in labels
    finally:
        app.destroy()
