"""Home view: the one screen a developer needs at the start of the day."""

from __future__ import annotations

import tkinter as tk

from .base import BaseView, action_button, card, empty_state, section, status_badge, tree


class HomeView(BaseView):
    def build(self):
        self.root = tk.Frame(self.parent, bg=self.colors["page"])
        self.root.pack(fill="both", expand=True)
        self._render()
        return self

    def refresh(self):
        for child in self.root.winfo_children():
            child.destroy()
        self._render()

    def _repo(self):
        return self.app.current_repo()

    def _render(self):
        section(self.root, "Your workspace", "One place to see what needs you today.")
        repo = self._repo()
        if repo is None:
            box = empty_state(
                self.root,
                "Start with a repository",
                "Pick a folder we discover, add any local folder, or clone from a Git URL. No account is required.",
                action="Choose repository",
                command=self.app.choose_repo,
            )
            box.pack(fill="both", expand=True, pady=12)
            actions = tk.Frame(self.root, bg=self.colors["page"])
            actions.pack(fill="x", padx=12, pady=(0, 12))
            action_button(actions, "Clone repository…", self.app.clone_repository).pack(side="left", padx=4)
            action_button(actions, "Refresh workspace", lambda: self.app.discover(callback=self.refresh)).pack(side="left", padx=4)
            return

        summary = card(self.root, repo.name, str(repo.path))
        summary.pack(fill="x", pady=(0, 10))
        badges = tk.Frame(summary, bg=self.colors["card"])
        badges.pack(fill="x", padx=14, pady=(0, 14))
        status_badge(badges, repo.health).pack(side="left", padx=(0, 6))
        tk.Label(badges, text=repo.summary, bg=self.colors["card"], fg=self.colors["muted"], font=("Segoe UI", 9)).pack(side="left")

        self._next_action(summary)
        self._quick_actions()

        work = card(self.root, "Repositories in this workspace")
        work.pack(fill="both", expand=True)
        columns = ("name", "health", "details", "location")
        widget = tree(
            work,
            columns,
            {"name": "Repository", "health": "Status", "details": "Details", "location": "Location"},
            {"name": 170, "health": 150, "details": 240, "location": 340},
        )
        for item in self.app.repositories:
            widget.insert("", "end", iid=str(item.path), values=(item.name, item.health, item.summary, str(item.path)))
        widget.pack(fill="both", expand=True, padx=14, pady=(4, 14))
        widget.bind("<Double-1>", lambda _e: self._open_selected(widget))
        widget.bind("<Return>", lambda _e: self._open_selected(widget))
        widget.bind("<space>", lambda _e: self._open_selected(widget))
        action_button(work, "Refresh workspace", lambda: self.app.discover(callback=self.refresh)).pack(anchor="w", padx=14, pady=(0, 14))

    def _next_action(self, parent):
        repo = self._repo()
        if repo.changed:
            title, message, command_id, view = (
                "Next: review your changes",
                "You have uncommitted work. Review it, stage what matters and commit with confidence.",
                "changes",
                "changes",
            )
        elif repo.behind:
            title, message, command_id, view = (
                "Next: update from remote",
                f"Your branch is {repo.behind} commit(s) behind. A fast-forward-only pull will never overwrite local work.",
                "smart-sync",
                "sync",
            )
        elif repo.ahead:
            title, message, command_id, view = (
                "Next: share your commits",
                f"You have {repo.ahead} commit(s) ready to push.",
                "smart-sync",
                "sync",
            )
        else:
            title, message, command_id, view = (
                "All clear",
                "Your branch is in sync. Browse every specialist tool when you need something deeper.",
                "all-commands",
                "tools",
            )
        box = tk.Frame(parent, bg=self.colors["soft"], highlightbackground=self.colors["border"], highlightthickness=1)
        box.pack(fill="x", padx=14, pady=(0, 4))
        tk.Label(box, text=title, bg=self.colors["soft"], fg=self.colors["soft_text"], font=("Segoe UI Semibold", 12)).pack(anchor="w", padx=14, pady=(12, 2))
        tk.Label(box, text=message, bg=self.colors["soft"], fg=self.colors["soft_message"], font=("Segoe UI", 10), wraplength=700, justify="left").pack(anchor="w", padx=14)
        action_button(box, f"Open {view.title()}", lambda: self.app.show_view(view), primary=True).pack(anchor="w", padx=14, pady=12)
        self.app.set_hint(command_id)

    def _quick_actions(self):
        box = card(self.root, "Quick actions")
        box.pack(fill="x", pady=(0, 10))
        row = tk.Frame(box, bg=self.colors["card"])
        row.pack(fill="x", padx=10, pady=(0, 14))
        actions = (
            ("Review changes", lambda: self.app.show_view("changes")),
            ("Fetch", lambda: self.app.run_git("fetch", "--all", "--prune")),
            ("Pull safely", lambda: self.app.run_git("pull", "--ff-only")),
            ("Push", lambda: self.app.run_git("push")),
            ("History", lambda: self.app.show_view("history")),
            ("Recover work", lambda: self.app.launch("recovery")),
        )
        for index, (label, command) in enumerate(actions):
            action_button(
                row,
                label,
                command,
                primary=index == 0,
            ).pack(side="left", padx=(4 if index == 0 else 2, 2))

    def _open_selected(self, widget):
        selection = widget.selection()
        if selection:
            self.app.open_repository(selection[0], refresh_view=True)


def build(app, parent):
    return HomeView(app, parent).build()
