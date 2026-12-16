"""Dry-run-first task workspaces across many repositories.

The window never runs Git while rendering. Planning inspects local worktrees
off the Tk thread, and creation only proceeds from a reviewed plan after
confirmation. Every skipped repository carries a visible reason.
"""

from __future__ import annotations
from github_command_center.ui.styles import ui_font, FONT_MONO

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from ..core.error_boundary import HANDLED_EXCEPTIONS
from ..services.task_workspace_service import (
    TaskWorkspaceService,
    slugify,
)
from .views.base import action_button, card, colors

ACTION_TONES = {
    "report": "#1d4ed8",
    "planned": "#b45309",
    "created": "#047857",
    "skipped": "#64748b",
    "error": "#b91c1c",
}


class TaskWorkspacesCenter(tk.Toplevel):
    """Create one isolated branch and worktree per repository for a task."""

    def __init__(self, app, _repo: object = None) -> None:
        super().__init__(app)
        self.app = app
        self.theme = app.theme
        self.service = getattr(app, "task_workspaces", None) or TaskWorkspaceService()
        self.title("Task workspaces")
        self.transient(app)
        self.geometry("1040x660")
        self.minsize(900, 540)
        self.configure(bg=colors(self)["page"])

        self.task = tk.StringVar()
        self.root_dir = tk.StringVar(value=str(Path.home() / "gccc-task-workspaces"))
        self.prefix = tk.StringVar(value="task/")
        self.base = tk.StringVar(value="HEAD")
        self.summary = tk.StringVar(value="Choose repositories, then plan a task workspace.")
        self.detail = tk.StringVar()
        self.repositories: list = []
        self.selected: set[str] | None = None
        self.plan = None
        self.report = None
        self._build()
        self.refresh()

    def _build(self) -> None:
        c = colors(self)
        wrapper = tk.Frame(self, bg=c["page"])
        wrapper.pack(fill="both", expand=True, padx=16, pady=16)

        intro = card(
            wrapper,
            "One task, one isolated workspace",
            "Plan creates a dry-run table first. Dirty and divergent repositories are skipped with a reason. Create makes local worktrees and writes a .code-workspace file; it never signs in or calls a forge.",
        )
        intro.pack(fill="x")

        controls = card(wrapper, "Task")
        controls.pack(fill="x", pady=(10, 0))
        body = tk.Frame(controls, bg=c["card"])
        body.pack(fill="x", padx=14, pady=(0, 10))
        for label, variable, width in (
            ("Task name", self.task, 18),
            ("Parent folder", self.root_dir, 38),
            ("Branch prefix", self.prefix, 12),
            ("Start point", self.base, 12),
        ):
            tk.Label(
                body,
                text=label,
                bg=c["card"],
                fg=c["muted"],
                font=ui_font(9),
            ).pack(side="left")
            tk.Entry(body, textvariable=variable, width=width, font=ui_font(10)).pack(
                side="left", padx=(5, 12)
            )
        action_button(body, "Choose folder", self._choose_folder).pack(side="left", padx=3)
        action_button(body, "Plan", self._plan, primary=True).pack(side="left", padx=3)
        action_button(body, "Create", self._create).pack(side="left", padx=3)
        action_button(body, "Export JSON", self._export).pack(side="left", padx=3)

        hint = tk.Frame(controls, bg=c["card"])
        hint.pack(fill="x", padx=14, pady=(0, 10))
        tk.Label(
            hint,
            textvariable=self.summary,
            bg=c["card"],
            fg=c["muted"],
            font=ui_font(9),
        ).pack(side="left")
        tk.Label(
            hint,
            text="Space toggles a repository",
            bg=c["card"],
            fg=c["muted"],
            font=ui_font(9),
        ).pack(side="right")

        main = tk.Frame(wrapper, bg=c["page"])
        main.pack(fill="both", expand=True, pady=(10, 0))
        main.columnconfigure(0, weight=2, minsize=360)
        main.columnconfigure(1, weight=3, minsize=440)
        main.rowconfigure(0, weight=1)

        left = card(main, "Repositories")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        left_body = tk.Frame(left, bg=c["card"])
        left_body.pack(fill="both", expand=True)
        buttons = tk.Frame(left_body, bg=c["card"])
        buttons.pack(fill="x", padx=14, pady=(0, 8))
        action_button(buttons, "Refresh", self.refresh).pack(side="left", padx=(0, 4))
        action_button(buttons, "Select all", self._select_all).pack(side="left", padx=4)
        action_button(buttons, "Clear", self._clear_selection).pack(side="left", padx=4)
        self.repo_tree = ttk.Treeview(
            left_body,
            columns=("include", "name", "state"),
            show="headings",
            height=12,
        )
        for key, text, width in (
            ("include", "", 36),
            ("name", "Repository", 170),
            ("state", "Local state", 250),
        ):
            self.repo_tree.heading(key, text=text)
            self.repo_tree.column(key, width=width, anchor="w")
        self.repo_tree.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        self.repo_tree.bind("<space>", lambda _e: self._toggle_selected())
        self.repo_tree.bind("<Double-1>", lambda _e: self._toggle_selected())

        right = card(main, "Plan and results")
        right.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        right_body = tk.Frame(right, bg=c["card"])
        right_body.pack(fill="both", expand=True)
        self.result_tree = ttk.Treeview(
            right_body,
            columns=("name", "action", "branch", "detail"),
            show="headings",
            height=12,
        )
        for key, text, width in (
            ("name", "Repository", 140),
            ("action", "Result", 90),
            ("branch", "Branch", 150),
            ("detail", "Why / output", 330),
        ):
            self.result_tree.heading(key, text=text)
            self.result_tree.column(key, width=width, anchor="w")
        for action, color in ACTION_TONES.items():
            self.result_tree.tag_configure(action, foreground=color)
        self.result_tree.pack(fill="both", expand=True, padx=14, pady=(0, 8))
        self.result_tree.bind("<<TreeviewSelect>>", lambda _e: self._show_detail())
        bottom = tk.Frame(right_body, bg=c["card"])
        bottom.pack(fill="x", padx=14, pady=(0, 14))
        tk.Label(
            bottom,
            textvariable=self.detail,
            bg=c["card"],
            fg=c["muted"],
            font=(FONT_MONO, 9),
            wraplength=760,
            justify="left",
        ).pack(side="left", fill="x", expand=True)

    # ------------------------------------------------------------ repository list
    def refresh(self) -> None:
        self.repositories = list(self.app.repositories)
        paths = {str(item.path) for item in self.repositories}
        if self.selected is None:
            self.selected = set(paths)
        else:
            previous = set(self.selected)
            self.selected = (previous & paths) | (paths - previous)
        self.repo_tree.delete(*self.repo_tree.get_children())
        if not self.repositories:
            self.repo_tree.insert(
                "", "end", iid="__empty__", values=("", "No repositories found", "Refresh the workspace first")
            )
        for item in self.repositories:
            path = str(item.path)
            mark = "✓" if path in self.selected else "○"
            self.repo_tree.insert("", "end", iid=path, values=(mark, item.name, item.summary))
        self._update_summary()

    def _selected_path(self) -> str | None:
        selection = self.repo_tree.selection()
        return str(selection[0]) if selection and selection[0] != "__empty__" else None

    def _toggle_selected(self) -> None:
        path = self._selected_path()
        if not path or self.selected is None:
            return
        if path in self.selected:
            self.selected.remove(path)
            mark = "○"
        else:
            self.selected.add(path)
            mark = "✓"
        values = list(self.repo_tree.item(path, "values"))
        values[0] = mark
        self.repo_tree.item(path, values=values)
        self._update_summary()

    def _select_all(self) -> None:
        if self.selected is not None:
            self.selected.update(str(item.path) for item in self.repositories)
            self.refresh()

    def _clear_selection(self) -> None:
        if self.selected is not None:
            self.selected.clear()
            self.refresh()

    def _targets(self) -> list:
        if self.selected is None:
            return []
        return [item for item in self.repositories if str(item.path) in self.selected]

    def _update_summary(self) -> None:
        self.summary.set(
            f"{len(self._targets())} of {len(self.repositories)} repositories selected"
        )

    def _choose_folder(self) -> None:
        folder = filedialog.askdirectory(parent=self, title="Choose task workspace parent")
        if folder:
            self.root_dir.set(str(Path(folder).resolve()))
            self.plan = None
            self.summary.set("Parent folder changed. Press Plan to review a fresh task workspace.")

    # -------------------------------------------------------------- plan and create
    def _settings(self) -> tuple[str, str, str, str]:
        return (
            self.task.get().strip(),
            self.root_dir.get().strip(),
            self.prefix.get().strip(),
            self.base.get().strip() or "HEAD",
        )

    def _plan(self) -> None:
        targets = self._targets()
        if not targets:
            messagebox.showinfo("Task workspaces", "Select at least one repository.", parent=self)
            return
        task, root, prefix, base = self._settings()
        if not task:
            messagebox.showinfo("Task workspaces", "Enter a task name first.", parent=self)
            return
        self.app.set_status(f"Planning task workspace '{task}'…")
        try:
            self.app.run_task_workspace(
                lambda: self.service.plan(
                    targets, task, root, branch_prefix=prefix, base=base
                ),
                on_done=self._show_plan,
            )
        except HANDLED_EXCEPTIONS as exc:
            messagebox.showerror("Task workspaces", str(exc), parent=self)

    def _plan_is_current(self) -> bool:
        if self.plan is None:
            return False
        task, root, prefix, base = self._settings()
        return (
            slugify(task) == self.plan.slug
            and Path(root).resolve() == Path(self.plan.root)
            and prefix.strip("/") == self.plan.branch_prefix
            and base == self.plan.base
        )

    def _create(self) -> None:
        plan = self.plan
        if plan is None or not self._plan_is_current():
            messagebox.showinfo("Task workspaces", "Plan the current task first.", parent=self)
            return
        planned = [item for item in plan.repositories if item.action == "planned"]
        if not planned:
            messagebox.showinfo("Task workspaces", "No safe repositories in this plan.", parent=self)
            return
        if self.app.prefs.get("confirm_destructive", True):
            confirmed = messagebox.askyesno(
                "Create task workspace",
                f"Create {len(planned)} local worktree(s) for '{plan.task}'?\n\n"
                "Dirty and divergent sources stay skipped. A .code-workspace file "
                "will be written for successfully created worktrees.",
                parent=self,
            )
            if not confirmed:
                return
        ready = plan
        self.app.set_status(f"Creating task workspace '{ready.task}'…")
        try:
            self.app.run_task_workspace(
                lambda: self.service.create(ready),
                on_done=self._show_report,
            )
        except HANDLED_EXCEPTIONS as exc:
            messagebox.showerror("Task workspaces", str(exc), parent=self)

    def _show_plan(self, plan, error: str | None) -> None:
        if error:
            self._fail(error)
            return
        self.plan = plan
        self.report = None
        self.result_tree.delete(*self.result_tree.get_children())
        for index, item in enumerate(plan.repositories):
            detail = item.reason or item.target
            self.result_tree.insert(
                "",
                "end",
                iid=str(index),
                values=(item.name, item.action, item.branch, detail),
                tags=(item.action,),
            )
        planned = sum(1 for item in plan.repositories if item.action == "planned")
        skipped = len(plan.repositories) - planned
        self.summary.set(f"Plan ready: {planned} safe, {skipped} skipped. Review before Create.")
        self.detail.set(f"Workspace file: {plan.workspace_file}")
        self.app.set_status(f"Task workspace plan ready for '{plan.task}'")

    def _show_report(self, report, error: str | None) -> None:
        if error:
            self._fail(error)
            return
        self.report = report
        self.result_tree.delete(*self.result_tree.get_children())
        for index, item in enumerate(report.results):
            output_lines = item.output.splitlines()
            detail = output_lines[0] if output_lines else item.reason
            self.result_tree.insert(
                "",
                "end",
                iid=str(index),
                values=(item.name, item.action, item.branch, detail),
                tags=(item.action,),
            )
        counts = report.summary
        self.summary.set(
            f"{counts.get('created', 0)} created · {counts.get('skipped', 0)} skipped · "
            f"{counts.get('error', 0)} errors"
        )
        self.detail.set(
            f"Workspace file: {report.workspace_file}" if report.workspace_file else "No worktrees were created."
        )
        self.app.set_status("Task workspace created")
        if report.workspace_file:
            self.app.discover()

    def _fail(self, error: str) -> None:
        self.app.set_status(f"Task workspace failed: {error}")
        messagebox.showerror("Task workspaces", error, parent=self)

    def _show_detail(self) -> None:
        selection = self.result_tree.selection()
        if not selection:
            return
        try:
            index = int(selection[0])
        except ValueError:
            return
        if self.report and index < len(self.report.results):
            item = self.report.results[index]
            self.detail.set(item.output or item.reason or item.target)
        elif self.plan and index < len(self.plan.repositories):
            item = self.plan.repositories[index]
            self.detail.set(f"{item.target}\n{item.reason}" if item.reason else item.target)

    def _export(self) -> None:
        if self.report is None and self.plan is None:
            messagebox.showinfo("Task workspaces", "Plan or create a task workspace first.", parent=self)
            return
        payload = self.report.to_json() if self.report else self.plan.to_json()
        target = filedialog.asksaveasfilename(
            parent=self,
            title="Export task workspace",
            defaultextension=".json",
            initialfile=f"task-{slugify(self.task.get()) or 'workspace'}.json",
            filetypes=[("JSON", "*.json"), ("All files", "*.*")],
        )
        if not target:
            return
        try:
            Path(target).write_text(payload, encoding="utf-8")
        except HANDLED_EXCEPTIONS as exc:
            messagebox.showerror("Task workspaces", str(exc), parent=self)
            return
        self.app.set_status(f"Task workspace report saved to {target}")


__all__ = ["TaskWorkspacesCenter"]
