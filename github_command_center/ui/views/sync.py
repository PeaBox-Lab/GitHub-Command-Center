"""Sync view: understand remote state before exchanging commits."""

from __future__ import annotations

import re

import tkinter as tk
from tkinter import messagebox, simpledialog

from ..styles import FONT_MONO, ui_font
from .base import BaseView, action_button, card, empty_state, scrollable_text

_CREDENTIALS = re.compile(r"(https?://)[^/@\s]+@")


def _redact(text: str) -> str:
    return _CREDENTIALS.sub(r"\1***@", text or "")


class SyncView(BaseView):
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
            empty_state(self.root, "No repository selected", "Choose a repository to synchronize.", action="Choose repository", command=self.app.choose_repo).pack(fill="both", expand=True)
            return

        box = card(self.root, "Remote state", "Pull is fast-forward only. It never overwrites local work.")
        box.pack(fill="x", pady=(0, 10))
        rows = tk.Frame(box, bg=self.colors["card"])
        rows.pack(fill="x", padx=14, pady=(0, 12))
        branch = self.safe("branch", "--show-current", default="") or "detached HEAD"
        upstream = self.safe("rev-parse", "--abbrev-ref", "@{upstream}", default="").strip()
        if upstream:
            ahead = self.safe("rev-list", "--count", "@{u}..HEAD", default="0").strip()
            behind = self.safe("rev-list", "--count", "HEAD..@{u}", default="0").strip()
        else:
            ahead = behind = "No upstream"
        for label, value in (("Branch", branch), ("Upstream", upstream or "Not set"), ("Ahead", ahead), ("Behind", behind)):
            line = tk.Frame(rows, bg=self.colors["card"])
            line.pack(fill="x", pady=2)
            tk.Label(line, text=label, bg=self.colors["card"], fg=self.colors["muted"], font=ui_font(9), width=10, anchor="w").pack(side="left")
            tk.Label(line, text=value, bg=self.colors["card"], fg=self.colors["text"], font=ui_font(10, semibold=True)).pack(side="left")

        actions = card(self.root, "Synchronize")
        actions.pack(fill="x", pady=(0, 10))
        row = tk.Frame(actions, bg=self.colors["card"])
        row.pack(fill="x", padx=12, pady=(0, 14))
        for label, command in (
            ("Fetch", lambda: self.app.run_git("fetch", "--all", "--prune")),
            ("Pull safely", lambda: self.app.run_git("pull", "--ff-only")),
            ("Push", lambda: self.app.run_git("push")),
            ("Set upstream", self.set_upstream),
        ):
            action_button(row, label, command, primary=label == "Pull safely").pack(side="left", padx=3)
        action_button(row, "Fetch preview", lambda: self.app.launch("fetch-preview")).pack(side="right", padx=3)
        action_button(row, "Smart sync", lambda: self.app.launch("smart-sync")).pack(side="right", padx=3)
        action_button(row, "Prune audit", lambda: self.app.launch("remote-prune")).pack(side="right", padx=3)

        remote_box = card(self.root, "Remotes")
        remote_box.pack(fill="both", expand=True)
        text_frame, text = scrollable_text(remote_box, wrap="none", font=(FONT_MONO, 9), bg=self.colors["code_soft_bg"], fg=self.colors["text"], bd=0, height=8)
        text_frame.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        text.insert("1.0", _redact(self.safe("remote", "-v", default="")
                                   or "No remotes configured. Add one with: git remote add origin <url>"))
        text.config(state="disabled")

    def set_upstream(self):
        branch = self.safe("branch", "--show-current", default="").strip()
        if not branch:
            messagebox.showinfo("Set upstream", "Switch to a branch first.", parent=self.root)
            return
        value = simpledialog.askstring("Set upstream", f"Upstream for {branch} (for example origin/{branch}):", parent=self.root)
        if value and value.strip():
            self.app.run_git("branch", "--set-upstream-to", value.strip())


def build(app, parent):
    return SyncView(app, parent).build()
