"""Searchable repository chooser used by the command center header."""

from __future__ import annotations
from github_command_center.ui.styles import ui_font

import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Callable, Sequence

from ..services.workspace_discovery import RepositoryInfo


class RepoPicker(tk.Toplevel):
    def __init__(
        self,
        parent,
        repositories: Sequence[RepositoryInfo],
        *,
        current: str = "",
        on_choose: Callable[[RepositoryInfo | str], None],
        on_clone: Callable[[], None] | None = None,
    ):
        super().__init__(parent)
        self.title("Choose a repository")
        self.geometry("760x560")
        self.minsize(560, 380)
        self.transient(parent)
        self._repos = list(repositories)
        self._on_choose = on_choose
        self._on_clone = on_clone
        self._query = tk.StringVar()
        self._build(current)
        self._render()
        self._search.focus_set()
        self.bind("<Escape>", lambda _e: self.destroy())
        self.bind("<Return>", lambda _e: self.choose())
        self.bind("<Up>", lambda _e: self._move(-1))
        self.bind("<Down>", lambda _e: self._move(1))

    def _build(self, current: str) -> None:
        top = ttk.Frame(self, padding=(12, 12, 12, 6))
        top.pack(fill="x")
        ttk.Label(top, text="Find", font=ui_font(9)).pack(side="left", padx=(0, 8))
        self._search = ttk.Entry(top, textvariable=self._query, font=ui_font(11))
        self._search.pack(side="left", fill="x", expand=True)
        self._query.trace_add("write", lambda *_: self._render())

        body = ttk.Frame(self, padding=(12, 0))
        body.pack(fill="both", expand=True)
        columns = ("name", "path", "health", "summary")
        self._tree = ttk.Treeview(body, columns=columns, show="headings", selectmode="browse")
        for name, heading, width in (
            ("name", "Repository", 170),
            ("path", "Location", 300),
            ("health", "Status", 130),
            ("summary", "Details", 220),
        ):
            self._tree.heading(name, text=heading)
            self._tree.column(name, width=width, anchor="w")
        self._tree.pack(side="left", fill="both", expand=True)
        scroll = ttk.Scrollbar(body, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self._tree.bind("<Double-1>", lambda _e: self.choose())
        for repo in self._repos:
            if str(repo.path) == current:
                self._tree.insert("", "end", iid=str(repo.path), values=self._values(repo))

        footer = ttk.Frame(self, padding=(12, 10))
        footer.pack(fill="x")
        ttk.Button(footer, text="Add folder…", command=self._add_folder).pack(side="left")
        if self._on_clone:
            ttk.Button(footer, text="Clone…", command=self._clone).pack(side="left", padx=6)
        ttk.Button(footer, text="Cancel", command=self.destroy).pack(side="right")
        ttk.Button(footer, text="Open selected", style="Accent.TButton", command=self.choose).pack(side="right", padx=6)

    @staticmethod
    def _values(repo: RepositoryInfo) -> tuple[str, str, str, str]:
        return repo.name, str(repo.path), repo.health, repo.summary

    def _render(self) -> None:
        query = self._query.get().strip().lower()
        self._tree.delete(*self._tree.get_children())
        for repo in self._repos:
            if query and query not in f"{repo.name} {repo.path} {repo.branch}".lower():
                continue
            self._tree.insert("", "end", iid=str(repo.path), values=self._values(repo))
        children = self._tree.get_children()
        if children:
            self._tree.selection_set(children[0])
        else:
            self._tree.insert("", "end", iid="__empty__", values=("No repositories found", "Add a folder or clone a repository to get started", "", ""))
            self._tree.selection_set("__empty__")

    def _move(self, delta: int) -> None:
        children = [item for item in self._tree.get_children() if item != "__empty__"]
        if not children:
            return
        current = self._tree.selection()
        index = children.index(current[0]) if current and current[0] in children else 0
        index = max(0, min(len(children) - 1, index + delta))
        self._tree.selection_set(children[index])
        self._tree.see(children[index])

    def _clone(self) -> None:
        self.destroy()
        if self._on_clone:
            self._on_clone()

    def _add_folder(self) -> None:
        folder = filedialog.askdirectory(parent=self)
        if folder:
            self.destroy()
            self._on_choose(folder)

    def choose(self) -> None:
        selection = self._tree.selection()
        if not selection:
            messagebox.showinfo("Choose a repository", "Select a repository or add a folder.", parent=self)
            return
        path = selection[0]
        if path == "__empty__":
            return
        chosen = next((repo for repo in self._repos if str(repo.path) == path), path)
        self.destroy()
        self._on_choose(chosen)
