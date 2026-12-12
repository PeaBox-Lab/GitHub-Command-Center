"""Workspace Profile Center: save and reopen common repository contexts."""

from __future__ import annotations
from github_command_center.ui.styles import ui_font

import json
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from ..core.command_gateway import git
from ..core.error_boundary import HANDLED_EXCEPTIONS
from ..services.workspace_health_service import WorkspaceHealthService
from ..services.workspace_profile_service import WorkspaceProfile, WorkspaceProfileService


class WorkspaceProfileCenter(tk.Toplevel):
    def __init__(self, parent, repo, profiles: WorkspaceProfileService | None = None):
        super().__init__(parent)
        self.repo = repo
        # Reuse the unified shell's store when opened from there. Standalone
        # legacy windows keep the local default store.
        self.service = profiles or getattr(parent, "profiles", None) or WorkspaceProfileService()
        self.health = WorkspaceHealthService()
        self.query = tk.StringVar()
        self.title("Workspace Profiles")
        self.geometry("860x540")
        self._build()
        self.refresh()

    def _build(self):
        top = ttk.Frame(self, padding=10)
        top.pack(fill="x")
        ttk.Label(top, text="Saved Workspaces", font=ui_font(14, semibold=True)).pack(side="left")
        actions = (
            ("Save current", self.save_current),
            ("Open", self.open_selected),
            ("Check health", self.check_health),
            ("Delete", self.delete_selected),
            ("Export", self.export_profiles),
            ("Import", self.import_profiles),
        )
        for text, command in actions:
            ttk.Button(top, text=text, command=command).pack(side="left", padx=3)
        ttk.Label(top, text="Filter:").pack(side="right", padx=4)
        ttk.Entry(top, textvariable=self.query, width=22).pack(side="right", padx=4)
        self.query.trace_add("write", lambda *_: self.refresh())

        self.tree = ttk.Treeview(
            self,
            columns=("name", "repo", "branch", "note", "health"),
            show="headings",
            height=16,
        )
        columns = (
            ("name", "Name", 140),
            ("repo", "Repository", 290),
            ("branch", "Branch", 120),
            ("note", "Note", 150),
            ("health", "Health", 120),
        )
        for key, title, width in columns:
            self.tree.heading(key, text=title)
            self.tree.column(key, width=width, anchor="w")
        self.tree.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.tree.bind("<Double-1>", lambda _event: self.open_selected())

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        all_rows = self.service.load()
        query = self.query.get().strip().casefold()
        self.rows = [
            profile
            for profile in all_rows
            if not query
            or query in " ".join(
                (profile.name, profile.repository, profile.branch, profile.note)
            ).casefold()
        ]
        for index, profile in enumerate(self.rows):
            self.tree.insert(
                "",
                "end",
                iid=str(index),
                values=(profile.name, profile.repository, profile.branch, profile.note, "Not checked"),
            )

    def selected(self):
        selection = self.tree.selection()
        return self.rows[int(selection[0])] if selection else None

    def save_current(self):
        name = simpledialog.askstring("Workspace profile", "Profile name", parent=self)
        if not name:
            return
        try:
            branch = git(self.repo, "branch", "--show-current")
        except HANDLED_EXCEPTIONS:
            branch = ""
        note = simpledialog.askstring("Workspace profile", "Optional note", parent=self) or ""
        self.service.upsert(
            WorkspaceProfile(name, str(Path(self.repo).resolve()), branch.strip(), note)
        )
        self.refresh()

    def open_selected(self):
        profile = self.selected()
        if not profile:
            return
        plan = self.health.open_plan(profile)
        if not plan.allowed:
            messagebox.showerror("Workspace Profiles", plan.message, parent=self)
            return
        if plan.confirmation and not messagebox.askyesno(
            "Workspace Profiles", plan.confirmation, parent=self
        ):
            return
        path = Path(profile.repository)
        if plan.switch:
            try:
                git(path, "switch", profile.branch)
            except HANDLED_EXCEPTIONS as exc:
                messagebox.showwarning(
                    "Workspace Profiles",
                    f"Opened repository, but branch switch failed:\n{exc}",
                    parent=self,
                )
        # Imported lazily: local_git_gui imports this center at module load time.
        from ..local_git_gui import LocalGitWindow

        LocalGitWindow(self, str(path))

    def check_health(self):
        targets = [self.selected()] if self.selected() else list(self.rows)
        for profile in [item for item in targets if item]:
            result = self.health.inspect(profile)
            index = self.rows.index(profile)
            if self.tree.exists(str(index)):
                values = list(self.tree.item(str(index), "values"))
                values[-1] = result.status
                self.tree.item(str(index), values=values)

    def delete_selected(self):
        profile = self.selected()
        if profile and messagebox.askyesno(
            "Workspace Profiles", f"Delete profile '{profile.name}'?", parent=self
        ):
            self.service.remove(profile.name)
            self.refresh()

    def export_profiles(self):
        target = filedialog.asksaveasfilename(
            parent=self,
            defaultextension=".json",
            initialfile="github-command-center-workspaces.json",
        )
        if target:
            self.service.export_to(target)

    def import_profiles(self):
        source = filedialog.askopenfilename(
            parent=self,
            filetypes=[("JSON", "*.json"), ("All files", "*.*")],
        )
        if not source:
            return
        try:
            raw = json.loads(Path(source).read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError) as exc:
            messagebox.showerror("Workspace Profiles", str(exc), parent=self)
            return
        if not isinstance(raw, list):
            messagebox.showerror(
                "Workspace Profiles", "Profile file must contain a JSON list.", parent=self
            )
            return
        count = sum(
            1
            for item in raw
            if isinstance(item, dict)
            and str(item.get("name") or "").strip()
            and str(item.get("repository") or "").strip()
        )
        decision = messagebox.askyesnocancel(
            "Workspace Profiles",
            f"Import {count} profile(s) from this file?\n\n"
            "Yes — replace all saved profiles.\n"
            "No — merge with existing profiles (safe default).\n"
            "Cancel — do not import.",
            parent=self,
        )
        if decision is None:
            return
        try:
            self.service.import_from(source, replace=bool(decision))
            self.refresh()
            messagebox.showinfo(
                "Workspace Profiles",
                f"Imported {count} profile(s) ({'replaced' if decision else 'merged'}).",
                parent=self,
            )
        except (OSError, ValueError, TypeError) as exc:
            messagebox.showerror("Workspace Profiles", str(exc), parent=self)
