from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from github_command_center.ui.styles import ui_font

from ..services import PreferencesService
from ..ui.accessibility import AccessibilityPreferences, apply_accessible_style, set_text_scale


class AccessibilityCenter(tk.Toplevel):
    def __init__(self, parent, repo=None):
        super().__init__(parent)
        self.title("Accessibility & Display")
        self.geometry("760x560")
        self.store = PreferencesService()
        self._build()
        self.load()

    def _build(self):
        frame = ttk.Frame(self, padding=18)
        frame.pack(fill="both", expand=True)
        self.high = tk.BooleanVar()
        self.large = tk.BooleanVar()
        self.motion = tk.BooleanVar()
        self.focus_var = tk.BooleanVar(value=True)
        ttk.Label(frame, text="Accessibility & Display", font=ui_font(16, semibold=True)).pack(anchor="w", pady=(0, 12))
        ttk.Checkbutton(frame, text="High contrast", variable=self.high).pack(anchor="w", pady=5)
        ttk.Checkbutton(frame, text="Large text and larger row targets", variable=self.large).pack(anchor="w", pady=5)
        ttk.Checkbutton(frame, text="Reduce motion / indeterminate animations", variable=self.motion).pack(anchor="w", pady=5)
        ttk.Checkbutton(frame, text="Enhanced keyboard focus indicators", variable=self.focus_var).pack(anchor="w", pady=5)
        ttk.Separator(frame).pack(fill="x", pady=14)
        ttk.Label(frame, text="Keyboard access", font=ui_font(11, semibold=True)).pack(anchor="w")
        ttk.Label(
            frame,
            text=(
                "Ctrl+K  Command Palette\n"
                "Tab / Shift+Tab  Move focus\n"
                "Enter / Space  Activate focused controls\n"
                "F5  Refresh active repository view\n"
                "Esc  Close dialogs where supported"
            ),
            justify="left",
        ).pack(anchor="w", pady=8)
        bar = ttk.Frame(frame)
        bar.pack(fill="x", pady=12)
        ttk.Button(bar, text="Apply now", command=self.apply, style="Accessible.TButton").pack(side="right")
        ttk.Button(bar, text="Reset defaults", command=self.reset).pack(side="right", padx=6)

    def load(self):
        prefs = self.store.load()
        self.high.set(bool(prefs.get("high_contrast", False)))
        self.large.set(bool(prefs.get("large_text", False)))
        self.motion.set(bool(prefs.get("reduced_motion", False)))
        self.focus_var.set(bool(prefs.get("focus_indicators", True)))
        self.apply(save=False)

    def prefs(self):
        return AccessibilityPreferences(self.high.get(), self.large.get(), self.motion.get(), self.focus_var.get())

    def apply(self, save=True):
        prefs = self.prefs()
        apply_accessible_style(self, prefs)
        set_text_scale(self, prefs.large_text)
        if save:
            current = self.store.load()
            current.update({
                "high_contrast": prefs.high_contrast,
                "large_text": prefs.large_text,
                "reduced_motion": prefs.reduce_motion,
                "focus_indicators": prefs.focus_indicators,
                "font_scale": 1.25 if prefs.large_text else 1.0,
            })
            self.store.save(current)
            callback = getattr(self.master, "_apply_accessibility_prefs", None)
            if callable(callback):
                callback()

    def reset(self):
        self.high.set(False)
        self.large.set(False)
        self.motion.set(False)
        self.focus_var.set(True)
        self.apply()
