"""Named workspace groups for multi-repository work.

Groups are local, non-secret definitions. Roots may contain nested Git
repositories; repositories are explicit working trees that should always be
included. Files exported next to a repository use relative paths, so the
definition can be committed and shared without leaking machine-specific paths.
"""

from __future__ import annotations
from github_command_center.ui.styles import ui_font

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from ..core.error_boundary import HANDLED_EXCEPTIONS
from ..services.workspace_groups_service import WorkspaceGroup, WorkspaceGroupService
from ..ui.onboarding import ONBOARDING_VERSION
from ..ui.views.base import action_button, card, colors

STATUS = "Local only. Nothing here signs in, calls a forge, or changes a repository."


class WorkspaceGroupsCenter(tk.Toplevel):
    """Create, apply and share named groups of workspace roots and repositories."""

    def __init__(self, app, _repo: object = None) -> None:
        super().__init__(app)
        self.app = app
        self.theme = app.theme
        self.service = WorkspaceGroupService(
            self._preference_dir(app) / ".gccc-workspace-groups.json"
        )
        self.title("Workspace groups")
        self.transient(app)
        self.geometry("1020x650")
        self.minsize(900, 540)
        self.configure(bg=colors(self)["page"])

        self.query = tk.StringVar()
        self.name = tk.StringVar()
        self.roots = tk.StringVar()
        self.repositories = tk.StringVar()
        self.tags = tk.StringVar()
        self.note = tk.StringVar()
        self.status = tk.StringVar(value=STATUS)
        self.groups: list[WorkspaceGroup] = []
        self.rows: list[WorkspaceGroup] = []
        self._build()
        self.refresh()

    @staticmethod
    def _preference_dir(app) -> Path:
        preferences = getattr(app, "_preferences", None)
        return Path(preferences.path).parent if preferences else Path.home()

    @staticmethod
    def _split_values(value: str) -> tuple[str, ...]:
        values: list[str] = []
        for item in value.replace("\n", ",").split(","):
            text = item.strip()
            if text and text not in values:
                values.append(text)
        return tuple(values)

    @staticmethod
    def _format_values(values: tuple[str, ...]) -> str:
        return ", ".join(values)

    def _build(self) -> None:
        c = colors(self)
        wrapper = tk.Frame(self, bg=c["page"])
        wrapper.pack(fill="both", expand=True, padx=16, pady=16)

        intro = card(
            wrapper,
            "One group, every related repository",
            "Roots scan nested folders for Git repositories. Add explicit repositories when they live outside a root. Export beside a repository to store relative paths in Git.",
        )
        intro.pack(fill="x")
        tk.Label(
            intro,
            textvariable=self.status,
            bg=c["card"],
            fg=c["muted"],
            font=ui_font(9),
            wraplength=940,
            justify="left",
        ).pack(anchor="w", padx=14, pady=(0, 12))

        body = tk.Frame(wrapper, bg=c["page"])
        body.pack(fill="both", expand=True, pady=(10, 0))
        body.columnconfigure(0, weight=1, minsize=420)
        body.columnconfigure(1, weight=1, minsize=420)
        body.rowconfigure(0, weight=1)

        left = card(body, "Saved groups")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self._build_list(left)

        right = card(body, "Group editor")
        right.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        self._build_editor(right)

    def _build_list(self, parent: tk.Widget) -> None:
        c = colors(self)
        toolbar = tk.Frame(parent, bg=c["card"])
        toolbar.pack(fill="x", padx=14, pady=(0, 8))
        tk.Label(toolbar, text="Filter", bg=c["card"], fg=c["muted"], font=ui_font(9)).pack(
            side="left"
        )
        ttk.Entry(toolbar, textvariable=self.query, width=24).pack(side="left", padx=(6, 12))
        self.query.trace_add("write", lambda *_: self.refresh())
        for label, command in (
            ("Use group", self.use_selected),
            ("Delete", self.delete_selected),
            ("Export…", self.export_groups),
            ("Import…", self.import_groups),
        ):
            action_button(toolbar, label, command).pack(side="left", padx=3)

        self.tree = ttk.Treeview(
            parent,
            columns=("name", "tags", "paths", "note"),
            show="headings",
            height=12,
        )
        for key, text, width in (
            ("name", "Name", 130),
            ("tags", "Tags", 120),
            ("paths", "Roots and repositories", 250),
            ("note", "Note", 130),
        ):
            self.tree.heading(key, text=text)
            self.tree.column(key, width=width, anchor="w")
        self.tree.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._load_selected())
        self.tree.bind("<Double-1>", lambda _e: self.use_selected())

    def _build_editor(self, parent: tk.Widget) -> None:
        c = colors(self)
        fields = tk.Frame(parent, bg=c["card"])
        fields.pack(fill="both", expand=True, padx=14, pady=(0, 8))
        for index, (label, variable) in enumerate(
            (
                ("Name", self.name),
                ("Roots (comma separated)", self.roots),
                ("Repositories (optional)", self.repositories),
                ("Tags (comma separated)", self.tags),
                ("Note", self.note),
            )
        ):
            tk.Label(
                fields,
                text=label,
                bg=c["card"],
                fg=c["muted"],
                font=("Segoe UI Semibold" if index == 0 else "Segoe UI", 9),
            ).grid(row=index * 2, column=0, columnspan=2, sticky="w", pady=(6, 2))
            entry = tk.Entry(fields, textvariable=variable, font=ui_font(10))
            entry.grid(row=index * 2 + 1, column=0, columnspan=2, sticky="ew", pady=(0, 4))

        controls = tk.Frame(parent, bg=c["card"])
        controls.pack(fill="x", padx=14, pady=(0, 14))
        action_button(controls, "Save group", self.save_group, primary=True).pack(
            side="left", padx=(0, 6)
        )
        action_button(controls, "Use current workspace", self._use_current_workspace).pack(
            side="left", padx=3
        )
        action_button(controls, "Choose folder", self._choose_folder).pack(side="left", padx=3)
        action_button(controls, "Add current repo", self._add_current_repo).pack(side="left", padx=3)

    # ------------------------------------------------------------------ groups
    def refresh(self) -> None:
        try:
            self.groups = self.service.load()
        except HANDLED_EXCEPTIONS as exc:
            self.status.set(f"Could not load groups: {exc}")
            return
        query = self.query.get().strip().casefold()
        self.rows = [group for group in self.groups if not query or query in group.search_text]
        self.tree.delete(*self.tree.get_children())
        for index, group in enumerate(self.rows):
            self.tree.insert(
                "",
                "end",
                iid=str(index),
                values=(
                    group.name,
                    self._format_values(group.tags),
                    self._format_values(group.paths),
                    group.note,
                ),
            )

    def _fields(self) -> WorkspaceGroup:
        return WorkspaceGroup(
            name=self.name.get(),
            roots=self._split_values(self.roots.get()),
            repositories=self._split_values(self.repositories.get()),
            tags=self._split_values(self.tags.get()),
            note=self.note.get(),
        )

    def _show_group(self, group: WorkspaceGroup) -> None:
        self.name.set(group.name)
        self.roots.set(self._format_values(group.roots))
        self.repositories.set(self._format_values(group.repositories))
        self.tags.set(self._format_values(group.tags))
        self.note.set(group.note)

    def selected_group(self) -> WorkspaceGroup | None:
        selection = self.tree.selection()
        if not selection:
            return None
        try:
            return self.rows[int(selection[0])]
        except (ValueError, IndexError):
            return None

    def _load_selected(self) -> None:
        group = self.selected_group()
        if group:
            self._show_group(group)
            self.status.set(f"Loaded '{group.name}'. Choose 'Use group' to scan its paths.")

    def save_group(self) -> None:
        try:
            group = self.service.validate(self._fields())
            self.groups = self.service.upsert(group)
        except HANDLED_EXCEPTIONS as exc:
            self.status.set(f"Could not save group: {exc}")
            return
        self.refresh()
        for index, saved in enumerate(self.rows):
            if saved.name.casefold() == group.name.casefold():
                self.tree.selection_set(str(index))
                break
        self.status.set(f"Saved '{group.name}' locally.")

    def use_selected(self) -> None:
        group = self.selected_group()
        if not group:
            self.status.set("Select a group to use.")
            return
        paths = list(group.paths)
        if not paths:
            self.status.set(f"'{group.name}' has no roots or repositories yet.")
            return
        changes = {
            "workspace_roots": paths,
            "onboarding_complete": True,
            "onboarding_version": ONBOARDING_VERSION,
        }
        self.app.prefs = self.app._preferences.update(**changes)
        self.app.discover()
        self.app.set_status(f"Using workspace group '{group.name}'")
        self.status.set(f"Scanning {len(paths)} path(s) from '{group.name}' in the background.")

    def delete_selected(self) -> None:
        group = self.selected_group()
        if not group:
            self.status.set("Select a group to delete.")
            return
        if not messagebox.askyesno("Workspace groups", f"Delete group '{group.name}'?", parent=self):
            return
        try:
            self.groups = self.service.remove(group.name)
        except HANDLED_EXCEPTIONS as exc:
            self.status.set(f"Could not delete group: {exc}")
            return
        self.refresh()
        self.status.set(f"Deleted '{group.name}' from this machine.")

    def export_groups(self) -> None:
        target = filedialog.asksaveasfilename(
            parent=self,
            defaultextension=".json",
            initialfile=".gccc-workspace-groups.json",
            title="Export workspace groups",
        )
        if not target:
            return
        try:
            path = self.service.export_to(target)
        except HANDLED_EXCEPTIONS as exc:
            self.status.set(f"Could not export groups: {exc}")
            return
        self.status.set(f"Exported groups to {path}. Review paths before committing the file.")

    def import_groups(self) -> None:
        source = filedialog.askopenfilename(
            parent=self,
            filetypes=[("JSON", "*.json"), ("All files", "*.*")],
            title="Import workspace groups",
        )
        if not source:
            return
        try:
            self.groups = self.service.import_from(source)
        except HANDLED_EXCEPTIONS as exc:
            messagebox.showerror("Workspace groups", str(exc), parent=self)
            return
        self.refresh()
        self.status.set(f"Imported groups merged into {self.service.path}.")

    # ------------------------------------------------------------ field helpers
    def _append_value(self, variable: tk.StringVar, value: str) -> None:
        values = list(self._split_values(variable.get()))
        if value not in values:
            values.append(value)
        variable.set(self._format_values(tuple(values)))

    def _use_current_workspace(self) -> None:
        roots = [str(item) for item in (self.app.prefs.get("workspace_roots") or [])]
        current = str(self.app.repo or "")
        self.roots.set(self._format_values(tuple(roots)))
        if current:
            self.repositories.set(self._format_values((current,)))
        self.status.set("Copied current roots and repository into the editor.")

    def _choose_folder(self) -> None:
        folder = filedialog.askdirectory(parent=self, title="Add a workspace root")
        if folder:
            self._append_value(self.roots, str(Path(folder).resolve()))
            self.status.set("Added a root. Nested repositories will be discovered when used.")

    def _add_current_repo(self) -> None:
        current = str(self.app.repo or "")
        if not current:
            self.status.set("Choose a repository first.")
            return
        self._append_value(self.repositories, current)
        self.status.set("Added the current repository to the group.")


__all__ = ["WorkspaceGroupsCenter"]
