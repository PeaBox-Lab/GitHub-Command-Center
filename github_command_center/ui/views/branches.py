"""Branches view: everyday branch operations with safe defaults."""

from __future__ import annotations

import tkinter as tk
from tkinter import simpledialog

from .base import BaseView, action_button, card, empty_state, tree


class BranchesView(BaseView):
    def build(self):
        self.root = tk.Frame(self.parent, bg=self.colors["page"])
        self.root.pack(fill="both", expand=True)
        self._render()
        return self

    def refresh(self):
        for child in self.root.winfo_children():
            child.destroy()
        self._render()

    def _render(self):
        if self.app.current_repo() is None:
            empty_state(self.root, "No repository selected", "Choose a repository to manage branches.", action="Choose repository", command=self.app.choose_repo).pack(fill="both", expand=True)
            return
        box = card(self.root, "Branches", "The current branch is marked with *. Deletion uses Git's safe -d mode.")
        box.pack(fill="x", pady=(0, 10))
        bar = tk.Frame(box, bg=self.colors["card"])
        bar.pack(fill="x", padx=12, pady=(0, 12))
        for label, command in (
            ("New branch", self.new),
            ("Switch", self.switch),
            ("Merge", self.merge),
            ("Delete safely", self.delete),
        ):
            action_button(bar, label, command, primary=label == "New branch").pack(side="left", padx=3)
        action_button(bar, "Worktrees", lambda: self.app.launch("worktrees")).pack(side="right", padx=3)
        action_button(bar, "Interactive rebase", lambda: self.app.launch("rebase")).pack(side="right", padx=3)

        self.branches = tree(
            box,
            ("name", "tracking", "ahead", "subject"),
            {"name": "Branch", "tracking": "Upstream", "ahead": "Status", "subject": "Last commit"},
            {"name": 220, "tracking": 220, "ahead": 120, "subject": 420},
        )
        self.branches.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self._load()

    def _load(self):
        self.branches.delete(*self.branches.get_children())
        lines = self.safe("branch", "-vv").splitlines()
        for index, line in enumerate(lines):
            current = line.startswith("*")
            parts = line.lstrip("* ").split()
            name = parts[0] if parts else ""
            tracking = ""
            if "[" in line and "]" in line:
                tracking = line.split("[", 1)[1].split("]", 1)[0]
            status = "current" if current else (tracking or "local")
            self.branches.insert("", "end", iid=str(index), values=(name, tracking, status, " ".join(parts[1:4])))

    def _name(self, prompt: str) -> str:
        return (simpledialog.askstring("Branches", prompt, parent=self.root) or "").strip()

    def new(self):
        name = self._name("New branch name:")
        if name:
            self.app.run_git("switch", "-c", name)

    def switch(self):
        name = self._name("Switch to branch:")
        if name:
            self.app.run_git("switch", name)

    def merge(self):
        name = self._name("Merge branch into current branch:")
        if name:
            self.app.run_git("merge", "--no-edit", name)

    def delete(self):
        name = self._name("Delete local branch (safe mode):")
        if name:
            self.app.run_git("branch", "-d", name)


def build(app, parent):
    return BranchesView(app, parent).build()
