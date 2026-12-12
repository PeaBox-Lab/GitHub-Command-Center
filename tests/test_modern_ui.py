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


def test_accent_foreground_is_present_and_dark_on_bright_accents():
    for name, palette in CORPORATE_PALETTES.items():
        assert palette["accent_fg"].startswith("#"), name
    assert CORPORATE_PALETTES["midnight"]["accent_fg"] != "#ffffff"
    assert CORPORATE_PALETTES["high_contrast"]["accent_fg"] == "#000000"
    assert CORPORATE_PALETTES["light"]["accent_fg"] == "#ffffff"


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

        # Single navigation: rail-owned Frame container, one view mapped.
        assert isinstance(app.content, tk.Frame)
        assert not isinstance(app.content, ttk.Notebook)
        app.show_view("home")
        app.update()

        def packed(frame):
            try:
                return bool(frame.pack_info())
            except tk.TclError:
                return False

        assert packed(app._views["home"][0])
        assert not packed(app._views["forge"][0])
    finally:
        app.destroy()


def test_legacy_scrollbar_helper_accepts_explicit_parent(tmp_path, monkeypatch):
    tk = pytest.importorskip("tkinter")
    from tkinter import ttk

    from github_command_center.services.preferences_service import PreferencesService
    from github_command_center.ui import shell
    from github_command_center.ui.table_layout import ensure_horizontal_scrollbar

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
        frame = ttk.Frame(app)
        frame.pack(fill="both", expand=True)
        tree = ttk.Treeview(frame, columns=("a",), show="headings")
        tree.heading("a", text="A")
        tree.pack(fill="both", expand=True)
        bar = ensure_horizontal_scrollbar(tree, frame)
        assert bar is not None
        assert ensure_horizontal_scrollbar(tree, frame) is bar
        assert str(tree.cget("xscrollcommand")).strip()
    finally:
        app.destroy()


def test_status_badge_uses_dark_health_colors(tmp_path, monkeypatch):
    tk = pytest.importorskip("tkinter")
    from github_command_center.services.preferences_service import PreferencesService
    from github_command_center.ui import shell
    from github_command_center.ui.views.base import (
        HEALTH_COLORS,
        HEALTH_COLORS_DARK,
        status_badge,
    )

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
        app.theme.set_mode("dark")
        badge = status_badge(app, "Ready")
        assert str(badge.cget("fg")) == HEALTH_COLORS_DARK["Ready"]
        assert HEALTH_COLORS_DARK["Ready"] != HEALTH_COLORS["Ready"]
        badge.destroy()
    finally:
        app.destroy()


def _make_app(tmp_path, monkeypatch):
    tk = pytest.importorskip("tkinter")
    from github_command_center.services.preferences_service import PreferencesService
    from github_command_center.ui import shell

    class TempPreferences(PreferencesService):
        def __init__(self):
            super().__init__(tmp_path / "prefs.json")

    monkeypatch.setattr(shell, "PreferencesService", TempPreferences)
    monkeypatch.setattr(shell, "discover_repositories", lambda *_a, **_k: [])
    try:
        return shell.CommandCenterApp(auto_onboard=False)
    except tk.TclError as exc:
        pytest.skip(f"Tk is not available: {exc}")


def test_tree_has_scrollbars_and_delegates_api(tmp_path, monkeypatch):
    pytest.importorskip("tkinter")
    from tkinter import ttk

    from github_command_center.ui.views.base import tree

    app = _make_app(tmp_path, monkeypatch)
    try:
        app.withdraw()
        widget = tree(app, ("a", "b"), {"a": "A", "b": "B"}, {"a": 80, "b": 120})
        widget.pack(fill="both", expand=True)
        app.update()
        assert any(isinstance(c, ttk.Scrollbar) for c in widget.winfo_children())
        assert str(widget.tree.cget("yscrollcommand")).strip()
        assert str(widget.tree.cget("xscrollcommand")).strip()
        widget.insert("", "end", values=("x", "y"))
        assert widget.get_children()
        assert widget.item(widget.get_children()[0], "values") == ("x", "y")
    finally:
        app.destroy()


def test_scrollable_text_attaches_scrollbars(tmp_path, monkeypatch):
    pytest.importorskip("tkinter")
    from tkinter import ttk

    from github_command_center.ui.views.base import scrollable_text

    app = _make_app(tmp_path, monkeypatch)
    try:
        app.withdraw()
        frame, text = scrollable_text(app, wrap="none")
        frame.pack(fill="both", expand=True)
        assert any(isinstance(c, ttk.Scrollbar) for c in frame.winfo_children())
        assert str(text.cget("yscrollcommand")).strip()
    finally:
        app.destroy()


def test_flow_row_wraps_when_narrow(tmp_path, monkeypatch):
    pytest.importorskip("tkinter")
    from types import SimpleNamespace

    from github_command_center.ui.views.base import FlowRow, action_button

    app = _make_app(tmp_path, monkeypatch)
    try:
        app.withdraw()
        row = FlowRow(app)
        row.pack(fill="x")
        buttons = [row.add(action_button(row, f"Button {i}", lambda: None)) for i in range(3)]
        app.update_idletasks()
        row._layout(SimpleNamespace(width=60))
        rows = {int(button.grid_info()["row"]) for button in buttons}
        assert len(rows) > 1
    finally:
        app.destroy()
