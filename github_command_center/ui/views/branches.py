"""Branches view: everyday branch operations with safe defaults."""

from __future__ import annotations

import re

import tkinter as tk
from tkinter import messagebox, simpledialog

from .base import BaseView, action_button, card, empty_state, tree

_BRANCH_NAME = re.compile(r"^[A-Za-z0-9._/-]+$")


class BranchesView(BaseView):
    def build(self):
        self.root = tk.Frame(self.parent, bg=self.colors["page"])
        self.root.pack(fill="both", expand=True)
        self._selected_branch = ""
        self._render()
        return self

    def refresh(self):
        self._selected_branch = self._selection()
        for child in self.root.winfo_children():
            child.destroy()
        self._render()

    def _render(self):
        if self.app.current_repo() is None:
            empty_state(self.root, "No repository selected", "Choose a repository to manage branches.", action="Choose repository", command=self.app.choose_repo).pack(fill="both", expand=True)
            return
        box = card(self.root, "Branches", "Select a branch to act on it. Delete uses Git's safe -d mode and refuses unmerged work.")
        box.pack(fill="x", pady=(0, 10))
        bar = tk.Frame(box, bg=self.colors["card"])
        bar.pack(fill="x", padx=12, pady=(0, 12))
        for label, command in (
            ("New branch", self.new),
            ("Switch to selected", self.switch),
            ("Merge selected", self.merge),
            ("Delete selected", self.delete),
        ):
            action_button(bar, label, command, primary=label == "New branch").pack(side="left", padx=3)
        action_button(bar, "Refresh", self.refresh).pack(side="left", padx=3)
        action_button(bar, "Worktrees", lambda: self.app.launch("worktrees")).pack(side="right", padx=3)
        action_button(bar, "Interactive rebase", lambda: self.app.launch("rebase")).pack(side="right", padx=3)

        self.branches = tree(
            box,
            ("name", "tracking", "ahead", "subject"),
            {"name": "Branch", "tracking": "Upstream", "ahead": "Status", "subject": "Last commit"},
            {"name": 220, "tracking": 220, "ahead": 120, "subject": 420},
        )
        self.branches.tag_configure("current", foreground=self.colors["accent"])
        self.branches.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.branches.bind("<Double-1>", lambda _e: self.switch())
        self._load()

    def _selection(self) -> str:
        if not hasattr(self, "branches"):
            return ""
        selected = self.branches.selection()
        return self.branches.item(selected[0], "values")[0] if selected else ""

    def _current(self) -> str:
        return self.safe("branch", "--show-current").strip()

    def _load(self):
        self.branches.delete(*self.branches.get_children())
        fmt = "%(refname:short)%09%(upstream:short)%09%(upstream:track)%09%(contents:subject)"
        current = self._current()
        lines = self.safe("for-each-ref", f"--format={fmt}", "refs/heads").splitlines()
        if not lines:
            self.branches.insert("", "end", iid="empty", values=("(no branches)", "—", "local", "Create your first branch with New branch"))
        for index, line in enumerate(lines):
            fields = (line.split("\t") + ["", "", "", ""])[:4]
            name, tracking, track, subject = (field.strip() for field in fields)
            status = "● current" if name == current else (track.strip("[]") or "local")
            self.branches.insert(
                "", "end", iid=str(index),
                values=(name, tracking, status, subject),
                tags=("current",) if name == current else (),
            )
        if self._selected_branch:
            for item in self.branches.get_children():
                if self.branches.item(item, "values")[0] == self._selected_branch:
                    self.branches.selection_set(item)
                    self.branches.see(item)
                    break

    def _name(self, prompt: str, initial: str = "") -> str:
        return (simpledialog.askstring("Branches", prompt, initialvalue=initial, parent=self.root) or "").strip()

    def new(self):
        name = self._name("New branch name:")
        if not name:
            return
        if not _BRANCH_NAME.match(name) or name.startswith("/") or name.endswith("/") or ".." in name:
            messagebox.showerror("New branch", "Use letters, numbers, '.', '_', '/' or '-' and no '..'.", parent=self.root)
            return
        self._selected_branch = name
        self.app.run_git("switch", "-c", name)

    def switch(self):
        name = self._selection() or self._name("Switch to branch:")
        if not name:
            return
        if name == self._current():
            messagebox.showinfo("Switch", f"Already on {name}.", parent=self.root)
            return
        self._selected_branch = name
        self.app.run_git("switch", name)

    def merge(self):
        name = self._selection() or self._name("Merge branch into current branch:")
        if not name:
            return
        current = self._current() or "detached HEAD"
        if name == current:
            messagebox.showinfo("Merge", "Select a different branch to merge.", parent=self.root)
            return
        if messagebox.askyesno(
            "Merge branch",
            f"Merge '{name}' into '{current}'?\n\nGit will refuse if the merge is not clean.",
            parent=self.root,
        ):
            self.app.run_git("merge", "--no-edit", name)

    def delete(self):
        name = self._selection() or self._name("Delete local branch (safe mode):")
        if not name:
            return
        if name == self._current():
            messagebox.showinfo("Delete branch", "You cannot delete the branch you are on.", parent=self.root)
            return
        if messagebox.askyesno(
            "Delete branch",
            f"Delete local branch '{name}'?\n\nGit's safe -d mode refuses branches with unmerged commits.",
            parent=self.root,
        ):
            self.app.run_git("branch", "-d", name)
            self._selected_branch = ""


def build(app, parent):
    return BranchesView(app, parent).build()
