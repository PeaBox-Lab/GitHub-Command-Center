"""Tools view: every specialist center, organized instead of dumped in a list."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from .. import command_registry as registry
from ..styles import ui_font
from .base import BaseView, action_button, card, tree


class ToolsView(BaseView):
    def build(self):
        self.root = tk.Frame(self.parent, bg=self.colors["page"])
        self.root.pack(fill="both", expand=True)
        self.category = tk.StringVar(value="All")
        self.query = tk.StringVar()
        self._selected_command = ""
        self._render()
        return self

    def refresh(self):
        for child in self.root.winfo_children():
            child.destroy()
        self._render()

    def _render(self):
        wrapper = ttk.Panedwindow(self.root, orient="horizontal")
        wrapper.pack(fill="both", expand=True)
        left = ttk.Frame(wrapper, width=190)
        right = ttk.Frame(wrapper)
        wrapper.add(left, weight=1)
        wrapper.add(right, weight=4)

        ttk.Label(left, text="Categories", font=ui_font(10, semibold=True)).pack(anchor="w", padx=10, pady=(12, 6))
        categories = ["All", "Favorites", *registry.categories()]
        self.nav = tk.Listbox(
            left,
            height=12,
            exportselection=False,
            font=ui_font(10),
            bd=0,
            highlightthickness=1,
            highlightbackground=self.colors["border"],
            bg=self.colors["card"],
            fg=self.colors["text"],
            selectbackground=self.colors["accent"],
            selectforeground=self.colors["accent_fg"],
        )
        for item in categories:
            self.nav.insert("end", item)
        if self.category.get() in categories:
            index = categories.index(self.category.get())
            self.nav.selection_set(index)
            self.nav.see(index)
        else:
            self.category.set("All")
            self.nav.selection_set(0)
        self.nav.pack(fill="both", expand=True, padx=8)
        self.nav.bind("<<ListboxSelect>>", lambda _e: self._category_selected())

        box = card(right, "All tools", "Search by name or intent. Press Enter or double-click to launch.")
        box.pack(fill="both", expand=True)
        bar = tk.Frame(box, bg=self.colors["card"])
        bar.pack(fill="x", padx=14, pady=(0, 10))
        entry = ttk.Entry(bar, textvariable=self.query, font=ui_font(10))
        entry.pack(side="left", fill="x", expand=True)
        entry.bind("<Return>", lambda _e: self.launch())
        entry.bind("<Control-d>", lambda _e: self.toggle_favorite())
        self.query.trace_add("write", lambda *_: self._load())
        action_button(bar, "Command palette", lambda: self.app.open_palette(), primary=True).pack(side="left", padx=6)

        # Actions above the tree: at small heights the packer clips the
        # bottom of the box first, so Launch must never live below it.
        bar2 = tk.Frame(box, bg=self.colors["card"])
        bar2.pack(fill="x", padx=14, pady=(0, 10))
        action_button(bar2, "Launch", self.launch, primary=True).pack(side="left", padx=3)
        action_button(bar2, "Toggle favorite", self.toggle_favorite).pack(side="left", padx=3)

        columns = ("name", "category", "description")
        self.list = tree(
            box,
            columns,
            {"name": "Tool", "category": "Category", "description": "What it does"},
            {"name": 200, "category": 100, "description": 340},
        )
        self.list.pack(fill="both", expand=True, padx=14)
        self.list.bind("<Double-1>", lambda _e: self.launch())
        self.list.bind("<Return>", lambda _e: self.launch())
        self.list.bind("<Control-d>", lambda _e: self.toggle_favorite())
        self.list.bind("<<TreeviewSelect>>", lambda _e: self._show_help())
        self.help = ttk.Label(box, text="", wraplength=780, justify="left")
        self.help.pack(anchor="w", padx=14, pady=(8, 4))
        self._load()

    def _category_selected(self):
        selection = self.nav.curselection()
        if selection:
            self.category.set(self.nav.get(selection[0]))
            self._load()

    def _commands(self):
        query = self.query.get().strip()
        choice = self.category.get()
        if choice == "Favorites":
            return [spec for spec in registry.search(query) if spec.id in self.app.prefs.get("favorites", [])]
        if choice == "All":
            return registry.search(query)
        return [spec for spec in registry.search(query) if spec.category == choice]

    def _load(self):
        self.list.delete(*self.list.get_children())
        for spec in self._commands():
            mark = "★ " if spec.id in self.app.prefs.get("favorites", []) else ""
            note = "" if spec.available() else " (not installed)"
            self.list.insert("", "end", iid=spec.id, values=(mark + spec.label, spec.category, spec.help + note))
        children = self.list.get_children()
        if not children:
            self.list.insert("", "end", iid="__empty__", values=("No tools match these filters", "", "Clear the search or choose another category."))
            children = self.list.get_children()
        if self._selected_command in children:
            self.list.selection_set(self._selected_command)
            self.list.see(self._selected_command)
        elif children:
            self.list.selection_set(children[0])
        self._show_help()

    def _selected(self):
        selection = self.list.selection()
        if selection and selection[0] == "__empty__":
            return None
        if selection:
            self._selected_command = selection[0]
        if self._selected_command not in self.list.get_children():
            return None
        return registry.get(self._selected_command)

    def _show_help(self):
        spec = self._selected()
        if spec:
            note = "" if spec.available() else f"  ⚠ {spec.unavailable_reason()}"
            self.help.config(text=f"{spec.help or spec.label}{note}")
        else:
            self.help.config(text="")

    def launch(self):
        spec = self._selected()
        if spec:
            self.app.launch(spec)

    def toggle_favorite(self):
        spec = self._selected()
        if spec:
            self.app.toggle_favorite(spec.id)
            self._load()


def build(app, parent):
    return ToolsView(app, parent).build()
