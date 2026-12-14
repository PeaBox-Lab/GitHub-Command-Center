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
        assert any("Commands" in label for label in labels)
        assert "Ctrl+K" in str(app._shortcut_label.cget("text"))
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
        forge_widget = app._views["forge"][1]._review_widgets["repository"][0]
        assert forge_widget.bind("<Return>").strip()
        assert _packed(forge_widget)
        forge_widget._gccc_toggle.invoke()
        app.update()
        assert not _packed(forge_widget)
        forge_widget._gccc_toggle.invoke()
        app.update()
        assert _packed(forge_widget)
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


def _make_repo(tmp_path):
    import subprocess

    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*args):
        subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)

    git("init", "-q", "-b", "main")
    git("config", "user.email", "test@example.invalid")
    git("config", "user.name", "Test")
    (repo / "a.txt").write_text("one\n", encoding="utf-8")
    git("add", ".")
    git("commit", "-qm", "one")
    (repo / "a.txt").write_text("two\n", encoding="utf-8")
    git("add", ".")
    git("commit", "-qm", "two")
    return repo


def _packed(widget):
    try:
        return bool(widget.pack_info())
    except Exception:
        return False


def test_git_service_text_returns_empty_for_clean_status(tmp_path):
    from github_command_center.services.git_service import GitService

    repo = _make_repo(tmp_path)
    assert GitService(str(repo)).text("status", "--porcelain=v1") == ""


def test_changes_clean_tree_history_preserve_and_sync_guidance(tmp_path, monkeypatch):
    import tkinter as tk

    pytest.importorskip("tkinter")
    repo = _make_repo(tmp_path)
    app = _make_app(tmp_path, monkeypatch)
    try:
        app.withdraw()
        app.repo = str(repo)

        app.show_view("changes")
        app.update()
        changes = app._views["changes"][1]
        values = [
            changes.files.item(item, "values")
            for item in changes.files.get_children()
        ]
        assert any("clean" in str(row).lower() for row in values)

        app.show_view("history")
        app.update()
        history = app._views["history"][1]
        first = history.commits.get_children()[0]
        history.commits.selection_set(first)
        history._detail()
        sha = history.commits.item(first, "values")[0]
        # Detail loads in the background: pump the event loop until it lands.
        import time as _time

        deadline = _time.monotonic() + 5
        detail_text = ""
        while _time.monotonic() < deadline:
            app.update()
            detail_text = history.detail.get("1.0", "end")
            if "two" in detail_text:
                break
            _time.sleep(0.02)
        assert "two" in detail_text
        history.refresh()
        app.update()
        selected = history.commits.selection()
        assert selected
        assert history.commits.item(selected[0], "values")[0] == sha

        app.show_view("sync")
        app.update()
        sync_view = app._views["sync"][1]
        texts = []

        def walk(widget):
            for child in widget.winfo_children():
                if isinstance(child, tk.Text):
                    texts.append(child.get("1.0", "end"))
                walk(child)

        walk(sync_view.root)
        assert any("No remotes configured" in text for text in texts)
    finally:
        app.destroy()


def test_home_workspace_tools_toggle(tmp_path, monkeypatch):
    pytest.importorskip("tkinter")
    repo = _make_repo(tmp_path)
    app = _make_app(tmp_path, monkeypatch)
    try:
        app.withdraw()
        app.repo = str(repo)
        app.show_view("home")
        app.update()
        home = app._views["home"][1]
        assert not _packed(home._tools_row)
        home._tools_toggle.invoke()
        app.update()
        assert _packed(home._tools_row)
        home._tools_toggle.invoke()
        app.update()
        assert not _packed(home._tools_row)
    finally:
        app.destroy()


def test_font_scale_token_scales_sizes():
    from github_command_center.ui.styles import get_font_scale, set_font_scale

    try:
        assert set_font_scale(1.5) == 1.5
        assert ui_font(10)[1] == 15
        assert set_font_scale(99) == 1.75
        assert set_font_scale("bad") == 1.0
        assert get_font_scale() == 1.0
    finally:
        set_font_scale(1.0)


def test_accessibility_prefs_apply_to_shell(gcc_app):
    from github_command_center.ui.styles import set_font_scale

    try:
        gcc_app._preferences.update(font_scale=1.5, high_contrast=False)
        gcc_app._apply_accessibility_prefs()
        assert ui_font(10)[1] == 15
    finally:
        set_font_scale(1.0)


def test_nav_button_focus_shows_hint(gcc_app):
    from github_command_center.ui.shell import NAVIGATION

    hint = next(item[3] for item in NAVIGATION if item[0] == "home")
    button = gcc_app._nav_buttons["home"]
    # Withdrawn test windows do not deliver real FocusIn events, so verify
    # the binding is registered and exercise its handler directly.
    assert button.bind("<FocusIn>").strip()
    assert button.bind("<FocusOut>").strip()
    gcc_app._show_hint(hint)
    assert gcc_app._status.get() == hint


def test_shadowed_center_modules_are_gone():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    for name in ("branches.py", "recovery.py", "releases.py"):
        assert not (root / "github_command_center" / "centers" / name).exists()


def test_home_view_has_scroll_canvas(gcc_app):
    gcc_app.show_view("home")
    gcc_app.update()
    view = gcc_app._views["home"][1]
    assert view._home_canvas.winfo_exists()


def test_repo_label_stays_short(gcc_app, tmp_path):
    repo = tmp_path / "a-very-long-repository-name-for-testing"
    repo.mkdir()
    gcc_app.repo = str(repo)
    gcc_app._update_repo_label()
    label = gcc_app._repo_label.get()
    assert label == repo.name
    assert len(label) < len(str(repo))
