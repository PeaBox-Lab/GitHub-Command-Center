"""Fast, keyboard-first command palette for the command center.

Features: fuzzy search, favorites, recents, category browsing, inline help and
capability-aware availability. Every command is launched through a callback so
the shell owns navigation and history.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable

from . import command_registry as registry
from .styles import ui_font


class CommandPalette(tk.Toplevel):
    """Searchable launcher. ``on_launch`` receives the selected CommandSpec."""

    def __init__(
        self,
        parent,
        *,
        on_launch: Callable[[registry.CommandSpec], object],
        favorites: list[str] | None = None,
        recents: list[str] | None = None,
        on_favorite: Callable[[str, bool], None] | None = None,
        title: str = "Command palette",
    ):
        super().__init__(parent)
        self.title(title)
        self.geometry("860x620")
        self.minsize(640, 420)
        self.transient(parent)
        self.resizable(True, True)
        self._on_launch = on_launch
        self._on_favorite = on_favorite
        self._favorites = list(favorites or [])
        self._recents = list(recents or [])
        self._results: list[registry.CommandSpec] = []
        self._category = tk.StringVar(value="All")

        self._build()
        self._render()
        self._query.focus_set()
        self.bind("<Escape>", lambda _e: self.destroy())
        self.bind("<Down>", lambda _e: self._move(1))
        self.bind("<Up>", lambda _e: self._move(-1))
        self.bind("<Control-d>", lambda _e: self._toggle_favorite())
        self.bind("<Return>", lambda _e: self.launch())

    def _build(self) -> None:
        top = ttk.Frame(self, padding=(12, 12, 12, 6))
        top.pack(fill="x")
        ttk.Label(top, text="⌕", font=ui_font(18)).pack(side="left", padx=(2, 10))
        self._query = ttk.Entry(top, font=ui_font(12))
        self._query.pack(side="left", fill="x", expand=True)
        self._query.bind("<KeyRelease>", lambda _e: self._render())
        ttk.Button(top, text="Close", command=self.destroy).pack(side="left", padx=(10, 0))

        filterbar = ttk.Frame(self, padding=(12, 0, 12, 8))
        filterbar.pack(fill="x")
        ttk.Label(filterbar, text="Category", font=ui_font(9)).pack(side="left", padx=(0, 8))
        choices = ["All", *registry.categories()]
        ttk.Combobox(
            filterbar,
            textvariable=self._category,
            values=choices,
            state="readonly",
            width=14,
        ).pack(side="left")
        self._category.trace_add("write", lambda *_: self._render())
        self._count = ttk.Label(filterbar, text="", font=ui_font(9), foreground=self._muted())
        self._count.pack(side="right")

        body = ttk.Frame(self, padding=(12, 0))
        body.pack(fill="both", expand=True)
        columns = ("name", "category", "favorite")
        self._tree = ttk.Treeview(body, columns=columns, show="headings", selectmode="browse")
        for name, heading, width in (
            ("name", "Command", 380),
            ("category", "Category", 120),
            ("favorite", "", 44),
        ):
            self._tree.heading(name, text=heading)
            self._tree.column(name, width=width, anchor="w" if name != "favorite" else "center")
        self._tree.pack(side="left", fill="both", expand=True)
        scroll = ttk.Scrollbar(body, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self._tree.bind("<Double-1>", lambda _e: self.launch())
        self._tree.bind("<Button-3>", lambda _e: self._toggle_favorite())

        help_frame = ttk.Frame(self, padding=(12, 8, 12, 12))
        help_frame.pack(fill="x")
        self._help = ttk.Label(help_frame, text="", wraplength=800, justify="left")
        self._help.pack(anchor="w", fill="x")
        self._status = ttk.Label(help_frame, text="↑↓ navigate   ↵ launch   Ctrl+D favorite   Esc close", font=ui_font(9), foreground=self._muted())
        self._status.pack(anchor="w", fill="x", pady=(4, 0))
        self._tree.bind("<<TreeviewSelect>>", lambda _e: self._show_help())

    def _muted(self) -> str:
        """Theme-aware muted foreground (the old fixed grey failed on dark)."""
        theme = getattr(self.winfo_toplevel(), "theme", None)
        palette = getattr(theme, "palette", None) or {}
        return str(palette.get("muted") or "#64748b")

    def _render(self) -> None:
        query = self._query.get().strip()
        category = None if self._category.get() == "All" else self._category.get()
        available = registry.search(query, category=category)
        if not query and category is None:
            ordered: list[registry.CommandSpec] = []
            for command_id in [*self._favorites, *self._recents]:
                spec = registry.get(command_id)
                if spec and spec not in ordered:
                    ordered.append(spec)
            ordered.extend(spec for spec in available if spec not in ordered)
            available = ordered
        self._results = available
        self._tree.delete(*self._tree.get_children())
        for spec in available:
            mark = "★" if spec.id in self._favorites else ""
            self._tree.insert(
                "",
                "end",
                iid=spec.id,
                values=(spec.label, spec.category, mark),
            )
        self._count.config(text=f"{len(available)} commands")
        if available:
            self._tree.selection_set(available[0].id)
            self._tree.see(available[0].id)
        else:
            self._tree.insert("", "end", iid="__empty__", values=("No commands match these filters", "", ""))
            self._tree.selection_set("__empty__")
        self._show_help()

    def _selected(self) -> registry.CommandSpec | None:
        selection = self._tree.selection()
        if not selection or selection[0] == "__empty__":
            return None
        return registry.get(selection[0])

    def _show_help(self) -> None:
        spec = self._selected()
        if not spec:
            self._help.config(text="")
            return
        note = "" if spec.available() else f"  ⚠ {spec.unavailable_reason()}"
        self._help.config(text=f"{spec.help or spec.label}{note}")

    def _move(self, delta: int) -> str:
        selection = self._tree.selection()
        if not selection or not self._results:
            return ""
        index = next((i for i, spec in enumerate(self._results) if spec.id == selection[0]), 0)
        index = max(0, min(len(self._results) - 1, index + delta))
        self._tree.selection_set(self._results[index].id)
        self._tree.see(self._results[index].id)
        self._show_help()
        return "break"

    def _toggle_favorite(self) -> None:
        spec = self._selected()
        if not spec:
            return
        if spec.id in self._favorites:
            self._favorites.remove(spec.id)
            favourite = False
        else:
            self._favorites.append(spec.id)
            favourite = True
        if self._on_favorite:
            self._on_favorite(spec.id, favourite)
        self._render()
        if spec.id in self._tree.get_children():
            self._tree.selection_set(spec.id)
            self._show_help()

    def favorites(self) -> list[str]:
        return list(self._favorites)

    def launch(self) -> None:
        spec = self._selected()
        if not spec:
            return
        self.destroy()
        self._on_launch(spec)
