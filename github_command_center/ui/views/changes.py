"""Changes view: the guided stage -> review -> commit workflow."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from .base import BaseView, action_button, card, empty_state, tree


class ChangesView(BaseView):
    def build(self):
        self.root = tk.Frame(self.parent, bg=self.colors["page"])
        self.root.pack(fill="both", expand=True)
        self._render()
        return self

    def refresh(self):
        for child in self.root.winfo_children():
            child.destroy()
        self._render()

    def _paths(self):
        return [self.files.item(item, "values")[1] for item in self.files.selection()]

    def _render(self):
        repo = self.app.current_repo()
        if repo is None:
            empty_state(
                self.root,
                "No repository selected",
                "Choose a repository to review and commit changes.",
                action="Choose repository",
                command=self.app.choose_repo,
            ).pack(fill="both", expand=True)
            return

        composer = card(self.root, "Commit", "Describe the change once, then stage only what belongs to it.")
        composer.pack(fill="x", pady=(0, 10))
        self.message = tk.Text(composer, height=3, font=("Segoe UI", 10), wrap="word", undo=True)
        self.message.pack(fill="x", padx=14, pady=(4, 8))
        buttons = tk.Frame(composer, bg=self.colors["card"])
        buttons.pack(fill="x", padx=10, pady=(0, 12))
        action_button(buttons, "Stage all", lambda: self.app.run_git("add", "--all")).pack(side="left", padx=3)
        action_button(buttons, "Unstage all", lambda: self.app.run_git("restore", "--staged", "--")).pack(side="left", padx=3)
        action_button(buttons, "Visual diff", lambda: self.app.launch("visual-diff")).pack(side="left", padx=3)
        action_button(buttons, "Commit", self.commit, primary=True).pack(side="right", padx=3)

        body = ttk.Panedwindow(self.root, orient="horizontal")
        body.pack(fill="both", expand=True)
        left = tk.Frame(body, bg=self.colors["card"], highlightbackground=self.colors["border"], highlightthickness=1)
        right = tk.Frame(body, bg=self.colors["card"], highlightbackground=self.colors["border"], highlightthickness=1)
        body.add(left, weight=3)
        body.add(right, weight=2)

        tk.Label(left, text="Working tree", bg=self.colors["card"], fg=self.colors["text"], font=("Segoe UI Semibold", 12)).pack(anchor="w", padx=12, pady=(10, 4))
        self.files = tree(
            left,
            ("state", "file"),
            {"state": "State", "file": "File"},
            {"state": 90, "file": 520},
        )
        self.files.pack(fill="both", expand=True, padx=10)
        self.files.bind("<<TreeviewSelect>>", lambda _e: self._preview())
        self.files.bind("<Double-1>", lambda _e: self._preview())

        filebar = tk.Frame(left, bg=self.colors["card"])
        filebar.pack(fill="x", padx=8, pady=10)
        action_button(filebar, "Stage selected", self.stage, primary=True).pack(side="left", padx=2)
        action_button(filebar, "Unstage selected", self.unstage).pack(side="left", padx=2)
        action_button(filebar, "Discard", self.discard).pack(side="left", padx=2)
        action_button(filebar, "Clean preview", self.clean).pack(side="left", padx=2)

        tk.Label(right, text="Diff preview", bg=self.colors["card"], fg=self.colors["text"], font=("Segoe UI Semibold", 12)).pack(anchor="w", padx=12, pady=(10, 4))
        self.preview = tk.Text(right, wrap="none", font=("Consolas", 9), bg=self.colors["code_bg"], fg=self.colors["code_fg"], insertbackground="white", bd=0)
        self.preview.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.preview.insert("1.0", "Select a file to see its diff.")

        status = self.safe("status", "--porcelain=v1")
        self.files.delete(*self.files.get_children())
        for index, line in enumerate(value for value in status.splitlines() if value.strip()):
            self.files.insert("", "end", iid=str(index), values=(line[:2].strip() or "??", line[3:]))

    def _preview(self):
        paths = self._paths()
        if not paths or self.app.repo is None:
            return
        diff = self.safe("diff", "--", paths[0])
        staged = self.safe("diff", "--cached", "--", paths[0])
        value = (staged or diff or "(no textual diff — binary or new file)").strip()
        self.preview.delete("1.0", "end")
        self.preview.insert("1.0", value)

    def stage(self):
        paths = self._paths()
        if paths:
            self.app.run_git("add", "--", *paths)

    def unstage(self):
        paths = self._paths()
        if paths:
            self.app.run_git("restore", "--staged", "--", *paths)

    def commit(self):
        message = self.message.get("1.0", "end").strip()
        if not message:
            messagebox.showwarning("Commit", "Write a commit message first.", parent=self.root)
            return
        self.app.run_git("commit", "-m", message)
        self.message.delete("1.0", "end")

    def discard(self):
        paths = self._paths()
        if paths and messagebox.askyesno(
            "Discard changes",
            "Permanently discard the selected tracked-file changes?\n\nThis cannot be undone by Git.",
            parent=self.root,
        ):
            self.app.run_git("restore", "--", *paths)

    def clean(self):
        preview = self.safe("clean", "-nd")
        if not preview.strip():
            messagebox.showinfo("Clean", "Nothing to clean.", parent=self.root)
            return
        if messagebox.askyesno("Clean", f"{preview}\n\nDelete these untracked items permanently?", parent=self.root):
            self.app.run_git("clean", "-fd")


def build(app, parent):
    return ChangesView(app, parent).build()
