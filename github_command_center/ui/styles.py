from __future__ import annotations

import sys
import tkinter as tk
from dataclasses import dataclass
from tkinter import ttk

# Platform-aware font tokens. Windows ships Segoe UI; macOS/Linux runners get
# their native families so text metrics stay sane instead of falling back to
# an arbitrary default. Semibold uses the Windows family or a bold weight.
_WINDOWS_UI = "Segoe UI"
FONT_FAMILY = (
    _WINDOWS_UI
    if sys.platform.startswith("win")
    else "Helvetica Neue"
    if sys.platform == "darwin"
    else "DejaVu Sans"
)
FONT_MONO = (
    "Consolas"
    if sys.platform.startswith("win")
    else "Menlo"
    if sys.platform == "darwin"
    else "DejaVu Sans Mono"
)


_FONT_SCALE = 1.0


def set_font_scale(scale) -> float:
    """Set the global UI font scale (clamped); returns the applied value."""
    global _FONT_SCALE
    try:
        value = float(scale)
    except (TypeError, ValueError):
        value = 1.0
    _FONT_SCALE = max(0.85, min(1.75, value))
    return _FONT_SCALE


def get_font_scale() -> float:
    return _FONT_SCALE


def ui_font(size: int = 10, *, semibold: bool = False) -> tuple:
    """Return a Tk font tuple for the current platform."""
    scaled = max(6, round(size * _FONT_SCALE))
    if semibold and sys.platform.startswith("win"):
        return (_WINDOWS_UI + " Semibold", scaled)
    if semibold:
        return (FONT_FAMILY, scaled, "bold")
    return (FONT_FAMILY, scaled)

# Developer-focused color themes. Every surface reads from the active palette;
# nothing here downloads assets, reads credentials or changes Git state.
CORPORATE_PALETTES = {
    "light": {
        "bg": "#f8f9fa",
        "nav_bg": "#212529",
        "nav_card": "#1f2937",
        "nav_hover": "#374151",
        "nav_text": "#d7deea",
        "nav_muted": "#9ca3af",
        "nav_active_fg": "#ffffff",
        "header_accent": "#4f46e5",
        "card_bg": "#ffffff",
        "card_border": "#dee2e6",
        "text": "#212529",
        "muted": "#6c757d",
        "accent": "#4f46e5",
        "accent_active": "#4338ca",
        "accent_fg": "#ffffff",
        "success": "#15803d",
        "warning": "#b45309",
        "error": "#b91c1c",
    },
    "dark": {
        "bg": "#1a1d23",
        "nav_bg": "#16191f",
        "nav_card": "#1f2937",
        "nav_hover": "#334155",
        "nav_text": "#d7deea",
        "nav_muted": "#8a9ba8",
        "nav_active_fg": "#ffffff",
        "header_accent": "#6366f1",
        "card_bg": "#212428",
        "card_border": "#30353d",
        "text": "#e0e0e0",
        "muted": "#94a3b8",
        "accent": "#6366f1",
        "accent_active": "#4f46e5",
        "accent_fg": "#ffffff",
        "success": "#10b981",
        "warning": "#f59e0b",
        "error": "#ef4444",
    },
    "midnight": {
        "bg": "#0b1020",
        "nav_bg": "#070b14",
        "nav_card": "#121a2b",
        "nav_hover": "#1d2a44",
        "nav_text": "#dbeafe",
        "nav_muted": "#93a4bd",
        "nav_active_fg": "#04121a",
        "header_accent": "#22d3ee",
        "card_bg": "#111a2c",
        "card_border": "#26334d",
        "text": "#e2e8f0",
        "muted": "#93a4bd",
        "accent": "#22d3ee",
        "accent_active": "#06b6d4",
        "accent_fg": "#04121a",
        "success": "#34d399",
        "warning": "#fbbf24",
        "error": "#fb7185",
    },
    "high_contrast": {
        "bg": "#000000",
        "nav_bg": "#000000",
        "nav_card": "#000000",
        "nav_hover": "#333300",
        "nav_text": "#ffffff",
        "nav_muted": "#ffff00",
        "nav_active_fg": "#000000",
        "header_accent": "#00ffff",
        "card_bg": "#000000",
        "card_border": "#ffffff",
        "text": "#ffffff",
        "muted": "#ffff00",
        "accent": "#00ffff",
        "accent_active": "#ffff00",
        "accent_fg": "#000000",
        "success": "#00ff88",
        "warning": "#ffff00",
        "error": "#ff6b6b",
    },
}

THEME_ORDER = ("light", "dark", "midnight", "high_contrast")
THEME_LABELS = {
    "light": "Light",
    "dark": "Dark",
    "midnight": "Midnight",
    "high_contrast": "High contrast",
}
DARK_THEMES = frozenset({"dark", "midnight", "high_contrast"})


@dataclass
class ThemePreferences:
    mode: str = "light"  # Any key in CORPORATE_PALETTES.
    last_used: str = "light"


class CorporateStyleManager:
    """Manage the active palette and ttk styling for all GCC surfaces."""

    def __init__(self, root: tk.Tk, mode: str = "light"):
        self.root = root
        self.theme = ThemePreferences(mode=mode if mode in CORPORATE_PALETTES else "light")
        self._palette = CORPORATE_PALETTES[self.theme.mode]
        self._setup_themes()
        self._apply_theme()

    def _setup_themes(self):
        """Select the base ttk theme; the active palette is applied in _apply_theme."""
        try:
            ttk.Style().theme_use("clam")
        except tk.TclError:
            pass

    def set_mode(self, mode: str) -> str:
        """Switch themes and return the active theme key."""
        if mode in CORPORATE_PALETTES:
            self.theme.mode = mode
            self.theme.last_used = mode
            self._palette = CORPORATE_PALETTES[mode]
            self._apply_theme()
        return self.theme.mode

    def cycle_theme(self) -> str:
        """Advance through the built-in themes in a predictable order."""
        index = THEME_ORDER.index(self.theme.mode) if self.theme.mode in THEME_ORDER else 0
        return self.set_mode(THEME_ORDER[(index + 1) % len(THEME_ORDER)])

    def apply(self) -> None:
        """Reapply the active palette. Safe for legacy windows to call."""
        self._apply_theme()

    def toggle_theme(self) -> str:
        """Backward-compatible alias for the old light/dark toggle."""
        return self.cycle_theme()

    def get_mode(self) -> str:
        return self.theme.mode

    @property
    def label(self) -> str:
        return THEME_LABELS.get(self.theme.mode, self.theme.mode.replace("_", " ").title())

    def is_dark(self) -> bool:
        return self.theme.mode in DARK_THEMES

    @property
    def palette(self) -> dict[str, str]:
        """Read-only view of active colors for tk widgets."""
        return dict(self._palette)

    def apply_to_tree(self, widget, *, depth: int = 8):
        """Recursively recolour plain tk.Frame/tk.Label widgets after a theme change."""
        if depth <= 0:
            return
        try:
            keys = widget.keys()
        except tk.TclError:
            return
        changes = {}
        if "background" in keys:
            changes["background"] = self._palette["bg"]
        if "foreground" in keys and isinstance(widget, tk.Label):
            changes["foreground"] = self._palette["text"]
        if changes:
            try:
                widget.config(**changes)
            except tk.TclError:
                pass
        for child in widget.winfo_children():
            self.apply_to_tree(child, depth=depth - 1)

    def _apply_theme(self):
        """Apply the current theme palette to all ttk styles."""
        p = self._palette

        self.root.configure(bg=p["bg"])

        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure(
            "TButton",
            font=ui_font(10),
            padding=(10, 7),
            background=p["card_bg"],
            foreground=p["text"],
        )
        style.map(
            "TButton",
            background=[("active", p["nav_hover"])],
        )

        style.configure(
            "Accent.TButton",
            font=ui_font(10, semibold=True),
            padding=(10, 7),
            background=p["accent"],
            foreground=p.get("accent_fg", "#ffffff"),
        )
        style.map(
            "Accent.TButton",
            background=[("active", p["accent_active"])],
        )

        style.configure(
            "Danger.TButton",
            font=ui_font(10, semibold=True),
            padding=(10, 7),
            background=p["error"],
            foreground=p.get("accent_fg", "#ffffff"),
        )
        style.map(
            "Danger.TButton",
            background=[("active", p["error"])],
        )

        style.configure(
            "Treeview",
            font=ui_font(10),
            rowheight=36,
            background=p["card_bg"],
            fieldbackground=p["card_bg"],
            foreground=p["text"],
            borderwidth=0,
        )
        style.configure(
            "Treeview.Heading",
            font=ui_font(10, semibold=True),
            padding=8,
            background=p["card_bg"],
            foreground=p["muted"],
        )
        style.map(
            "Treeview",
            background=[("selected", p["accent"])],
            foreground=[("selected", p.get("accent_fg", "#ffffff"))],
        )

        style.configure(
            "TNotebook",
            background=p["bg"],
            borderwidth=0,
        )
        style.configure(
            "TNotebook.Tab",
            font=ui_font(10, semibold=True),
            padding=(12, 6),
            background=p["bg"],
            foreground=p["muted"],
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", p["accent"])],
            foreground=[("selected", p.get("accent_fg", "#ffffff"))],
        )
        style.configure("TEntry", padding=6)
        style.configure("TCombobox", padding=6)


def _style_manager(widget) -> CorporateStyleManager | None:
    """Find the nearest ancestor's active theme manager, if any."""
    current = widget
    seen: set[int] = set()
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        manager = getattr(current, "theme", None)
        if isinstance(manager, CorporateStyleManager):
            return manager
        current = getattr(current, "master", None)
    return None


def apply_modern_style(widget) -> ttk.Style:
    """Legacy compatibility function - applies modern corporate style to widget.

    When opened from the unified shell, delegate to its active theme so legacy
    centers cannot reset shared ttk styles to the hardcoded light palette.
    Standalone legacy windows keep the original light fallback.
    """
    manager = _style_manager(widget)
    if manager is not None:
        manager.apply()
        return ttk.Style(widget)
    style = ttk.Style(widget)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    style.configure("TButton", font=ui_font(9), padding=(10, 7), background="#f8fafc")
    style.map("TButton", background=[("active", "#e5e7eb")])
    style.configure(
        "Accent.TButton",
        font=ui_font(9, semibold=True),
        padding=(11, 7),
        background="#4f46e5",
        foreground="white",
    )
    style.map("Accent.TButton", background=[("active", "#4338ca")])
    style.configure("Treeview", font=ui_font(9), rowheight=32, background="white", fieldbackground="white", borderwidth=0)
    style.configure("Treeview.Heading", font=ui_font(9, semibold=True), padding=8, background="#f1f5f9", foreground="#334155")
    style.map("Treeview", background=[("selected", "#e0e7ff")], foreground=[("selected", "#111827")])
    style.configure("TNotebook", background="white", borderwidth=0)
    style.configure("TNotebook.Tab", font=ui_font(9), padding=(10, 7))
    return style
