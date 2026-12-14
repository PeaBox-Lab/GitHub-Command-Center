"""History view: readable log with a detail pane."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from ..styles import FONT_MONO, ui_font
from .base import BaseView, action_button, card, empty_state, scrollable_text, set_initial_sash, tree


class HistoryView(BaseView):
    def build(self):
        self.root = tk.Frame(self.parent, bg=self.colors["page"])
        self.root.pack(fill="both", expand=True)
        self.query = tk.StringVar()
        self._search_job: str | None = None
        self._selected_sha = ""
        self._detail_token = 0
        self._render()
        return self

    def refresh(self):
        if hasattr(self, "commits"):
            selection = self.commits.selection()
            if selection:
                values = self.commits.item(selection[0], "values")
                self._selected_sha = str(values[0]) if values else ""
        for child in self.root.winfo_children():
            child.destroy()
        self._render()

    def _render(self):
        if self.app.current_repo() is None:
            empty_state(self.root, "No repository selected", "Choose a repository to browse its history.", action="Choose repository", command=self.app.choose_repo).pack(fill="both", expand=True)
            return

        box = card(self.root, "Commit history", "Search commits, select one, then inspect the full change.")
        box.pack(fill="x", pady=(0, 10))
        row = tk.Frame(box, bg=self.colors["card"])
        row.pack(fill="x", padx=14, pady=(0, 12))
        entry = ttk.Entry(row, textvariable=self.query, font=ui_font(10))
        entry.pack(side="left", fill="x", expand=True)
        entry.bind("<KeyRelease>", lambda _e: self._schedule_load())
        entry.bind("<Return>", lambda _e: self._load())
        action_button(row, "Clear", self._clear).pack(side="left", padx=6)
        action_button(row, "Graph view", lambda: self.app.launch("graph")).pack(side="left", padx=3)
        action_button(row, "Commit inspector", lambda: self.app.launch("history")).pack(side="left", padx=3)

        body = ttk.Panedwindow(self.root, orient="horizontal")
        body.pack(fill="both", expand=True)
        left = tk.Frame(body, bg=self.colors["card"], highlightbackground=self.colors["border"], highlightthickness=1)
        right = tk.Frame(body, bg=self.colors["card"], highlightbackground=self.colors["border"], highlightthickness=1)
        body.add(left, weight=3)
        body.add(right, weight=2)
        set_initial_sash(body, 0.55)

        self.commits = tree(
            left,
            ("hash", "date", "author", "subject"),
            {"hash": "Commit", "date": "Date", "author": "Author", "subject": "Subject"},
            {"hash": 70, "date": 82, "author": 95, "subject": 160},
        )
        self.commits.pack(fill="both", expand=True, padx=10, pady=10)
        self.commits.bind("<<TreeviewSelect>>", lambda _e: self._detail())

        detail_frame, self.detail = scrollable_text(right, wrap="word", height=6, font=(FONT_MONO, 9), bg=self.colors["code_bg"], fg=self.colors["code_fg"], bd=0)
        detail_frame.pack(fill="both", expand=True, padx=10, pady=10)
        self._load()

    def _clear(self):
        self.query.set("")
        self._load()

    def _schedule_load(self):
        if self._search_job:
            self.root.after_cancel(self._search_job)

        def run():
            self._search_job = None
            self._load()

        self._search_job = self.root.after(180, run)

    def _load(self):
        query = self.query.get().strip()
        self.commits.delete(*self.commits.get_children())
        args = ["log", "-200", "--date=short", "--pretty=format:%h%x09%ad%x09%an%x09%s"]
        if query:
            args.insert(1, f"--grep={query}")
        value = self.safe(*args)
        for index, line in enumerate(value.splitlines()):
            fields = (line.split("\t") + ["", "", "", ""])[:4]
            self.commits.insert("", "end", iid=str(index), values=tuple(field.strip() for field in fields))
        self.detail.delete("1.0", "end")
        if not value.strip():
            message = "No commits match this search." if query else "No commits yet. Make your first commit in the Changes view."
            self.commits.insert("", "end", values=("", "", "", message))
            self.detail.insert("1.0", message)
        else:
            self.detail.insert("1.0", "Select a commit to see its full details.")
            if self._selected_sha:
                for item in self.commits.get_children():
                    values = self.commits.item(item, "values")
                    if values and str(values[0]) == self._selected_sha:
                        self.commits.selection_set(item)
                        self.commits.see(item)
                        self._detail()
                        break

    def _detail(self):
        selection = self.commits.selection()
        if not selection:
            return
        values = self.commits.item(selection[0], "values")
        sha = values[0] if values else ""
        if not sha:
            return
        self._selected_sha = str(sha)
        self._detail_token = getattr(self, "_detail_token", 0) + 1
        token = self._detail_token
        self.detail.delete("1.0", "end")
        self.detail.insert("1.0", "Loading commit details…")
        self.app.run_git_text(
            ("show", "--stat", "--format=fuller", str(sha)),
            lambda value, error=None: self._show_detail(token, value, error),
        )

    def _show_detail(self, token: int, value, error) -> None:
        if token != getattr(self, "_detail_token", None):
            return  # a newer selection superseded this response
        if not hasattr(self, "detail") or not self.detail.winfo_exists():
            return
        self.detail.delete("1.0", "end")
        self.detail.insert("1.0", f"Could not load commit: {error}" if error else (value or ""))


def build(app, parent):
    return HistoryView(app, parent).build()
