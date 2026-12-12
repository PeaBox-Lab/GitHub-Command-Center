"""Safe multi-repository operations.

This specialist window never runs Git while rendering. A plan is always
dry-run first, and a real run asks for confirmation; the service decides per
repository and explains every skip instead of failing the whole batch.
"""

from __future__ import annotations
from github_command_center.ui.styles import ui_font, FONT_MONO

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from ..core.error_boundary import HANDLED_EXCEPTIONS
from ..services.fleet_operations_service import (
    CHECKOUT,
    EXEC,
    FETCH,
    GREP,
    OPERATIONS,
    PULL,
    PUSH,
    STATUS,
    FleetOperationsService,
)
from ..services.fleet_recipes_service import FleetRecipe, FleetRecipeService
from .views.base import action_button, card, colors

LABELS = {
    STATUS: "Status",
    FETCH: "Fetch",
    PULL: "Pull (ff-only)",
    PUSH: "Push",
    CHECKOUT: "Create branch",
    EXEC: "Run command",
    GREP: "Search code",
}

ACTION_TONES = {
    "report": "#1d4ed8",
    "planned": "#b45309",
    "run": "#047857",
    "skipped": "#64748b",
    "error": "#b91c1c",
}


class FleetOperationsCenter(tk.Toplevel):
    """A reviewable table of decisions and results across the workspace."""

    def __init__(self, app, _repo: object = None) -> None:
        super().__init__(app)
        self.app = app
        self.theme = app.theme
        self.service = FleetOperationsService()
        self.title("Fleet operations")
        self.transient(app)
        self.geometry("1040x660")
        self.minsize(900, 540)
        c = colors(self)
        self.configure(bg=c["page"])

        self.operation = tk.StringVar(value=STATUS)
        self.branch = tk.StringVar()
        self.argument = tk.StringVar()
        self.recipe = tk.StringVar()
        self.recipes = getattr(app, "fleet_recipes", None) or FleetRecipeService(
            self._preference_dir(app) / ".gccc-fleet-recipes.json"
        )
        self.summary = tk.StringVar(value="Choose repositories, then plan a safe operation.")
        self.detail = tk.StringVar()
        self.selected: set[str] | None = None
        self.repositories: list = []
        self.report = None
        self._build()
        self.refresh()

    @staticmethod
    def _preference_dir(app) -> Path:
        preferences = getattr(app, "_preferences", None)
        return Path(preferences.path).parent if preferences else Path.home()

    def _build(self) -> None:
        c = colors(self)
        wrapper = tk.Frame(self, bg=c["page"])
        wrapper.pack(fill="both", expand=True, padx=16, pady=16)

        intro = card(
            wrapper,
            "Fleet operations are dry-run first",
            "Plan shows exactly what would happen. Dirty, divergent and unpublished branches are skipped with a reason. Run command uses argv with no implicit shell; nothing here signs in or calls a forge.",
        )
        intro.pack(fill="x")

        controls = card(wrapper, "Operation")
        controls.pack(fill="x", pady=(10, 0))
        row = tk.Frame(controls, bg=c["card"])
        row.pack(fill="x", padx=14, pady=(0, 8))
        tk.Label(row, text="Action", bg=c["card"], fg=c["muted"], font=ui_font(9)).pack(side="left")
        ttk.Combobox(
            row,
            textvariable=self.operation,
            values=[LABELS[name] for name in OPERATIONS],
            state="readonly",
            width=20,
        ).pack(side="left", padx=(6, 14))
        action_button(row, "Plan", self._plan, primary=True).pack(side="left", padx=(4, 4))
        action_button(row, "Run", self._run).pack(side="left", padx=4)
        action_button(row, "Export JSON", self._export).pack(side="left", padx=4)

        inputs = tk.Frame(controls, bg=c["card"])
        inputs.pack(fill="x", padx=14, pady=(0, 8))
        tk.Label(inputs, text="Branch", bg=c["card"], fg=c["muted"], font=ui_font(9)).pack(side="left")
        tk.Entry(inputs, textvariable=self.branch, width=18, font=ui_font(10)).pack(side="left", padx=(6, 14))
        tk.Label(inputs, text="Command / pattern", bg=c["card"], fg=c["muted"], font=ui_font(9)).pack(side="left")
        tk.Entry(inputs, textvariable=self.argument, width=34, font=ui_font(10)).pack(side="left", padx=6)

        recipe_row = tk.Frame(controls, bg=c["card"])
        recipe_row.pack(fill="x", padx=14, pady=(0, 10))
        tk.Label(recipe_row, text="Recipe", bg=c["card"], fg=c["muted"], font=ui_font(9)).pack(side="left")
        self.recipe_box = ttk.Combobox(
            recipe_row,
            textvariable=self.recipe,
            values=self._recipe_names(),
            state="readonly",
            width=28,
        )
        self.recipe_box.pack(side="left", padx=(6, 10))
        action_button(recipe_row, "Load", self._load_recipe).pack(side="left", padx=4)
        action_button(recipe_row, "Save current", self._save_recipe).pack(side="left", padx=4)
        action_button(recipe_row, "Delete", self._delete_recipe).pack(side="left", padx=4)
        action_button(recipe_row, "Export YAML", self._export_workflow).pack(side="left", padx=4)

        hint = tk.Frame(controls, bg=c["card"])
        hint.pack(fill="x", padx=14, pady=(0, 12))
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

        body = tk.Frame(wrapper, bg=c["page"])
        body.pack(fill="both", expand=True, pady=(10, 0))
        body.columnconfigure(0, weight=2, minsize=380)
        body.columnconfigure(1, weight=3, minsize=440)
        body.rowconfigure(0, weight=1)

        left = card(body, "Repositories")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        left_body = tk.Frame(left, bg=c["card"])
        left_body.pack(fill="both", expand=True)
        left_buttons = tk.Frame(left_body, bg=c["card"])
        left_buttons.pack(fill="x", padx=14, pady=(0, 8))
        action_button(left_buttons, "Refresh workspace", self._refresh_repositories).pack(side="left", padx=(0, 4))
        action_button(left_buttons, "Select all", self._select_all).pack(side="left", padx=4)
        action_button(left_buttons, "Clear", self._clear_selection).pack(side="left", padx=4)
        self.repo_tree = ttk.Treeview(
            left_body,
            columns=("include", "name", "state"),
            show="headings",
            height=12,
        )
        for key, text, width in (
            ("include", "", 36),
            ("name", "Repository", 180),
            ("state", "Local state", 260),
        ):
            self.repo_tree.heading(key, text=text)
            self.repo_tree.column(key, width=width, anchor="w")
        self.repo_tree.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        self.repo_tree.bind("<space>", lambda _e: self._toggle_selected())
        self.repo_tree.bind("<Double-1>", lambda _e: self._toggle_selected())

        right = card(body, "Results")
        right.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        right_body = tk.Frame(right, bg=c["card"])
        right_body.pack(fill="both", expand=True)
        self.result_tree = ttk.Treeview(
            right_body,
            columns=("name", "action", "reason", "output"),
            show="headings",
            height=12,
        )
        for key, text, width in (
            ("name", "Repository", 150),
            ("action", "Result", 90),
            ("reason", "Why", 260),
            ("output", "Output", 320),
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
            wraplength=780,
            justify="left",
        ).pack(side="left", fill="x", expand=True)
        action_button(bottom, "Open repository", self._open_selected).pack(side="right", padx=(8, 0))

    # ------------------------------------------------------------ repository list
    def refresh(self) -> None:
        self._refresh_repositories()

    def _refresh_repositories(self) -> None:
        self.repositories = list(self.app.repositories)
        paths = {str(item.path) for item in self.repositories}
        if self.selected is None:
            self.selected = set(paths)
        else:
            previous = set(self.selected)
            self.selected = (previous & paths) | (paths - previous)
        self.repo_tree.delete(*self.repo_tree.get_children())
        if not self.repositories:
            self.repo_tree.insert("", "end", iid="__empty__", values=("", "No repositories found", "Refresh the workspace first"))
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
        if self.selected is None:
            return
        self.selected.update(str(item.path) for item in self.repositories)
        self._refresh_repositories()

    def _clear_selection(self) -> None:
        if self.selected is not None:
            self.selected.clear()
            self._refresh_repositories()

    def _targets(self) -> list:
        if self.selected is None:
            return []
        return [item for item in self.repositories if str(item.path) in self.selected]

    def _update_summary(self) -> None:
        count = len(self._targets())
        self.summary.set(f"{count} of {len(self.repositories)} repositories selected")

    # ---------------------------------------------------------------- operations
    def _current_operation(self) -> str:
        label = self.operation.get()
        return next((name for name in OPERATIONS if LABELS[name] == label), STATUS)

    def _plan(self) -> None:
        self._start(dry_run=True)

    def _run(self) -> None:
        operation = self._current_operation()
        targets = self._targets()
        if operation == STATUS:
            self._start(dry_run=True)
            return
        if not targets:
            messagebox.showinfo("Fleet operations", "Select at least one repository.", parent=self)
            return
        if self.app.prefs.get("confirm_destructive", True):
            verb = LABELS[operation].lower()
            detail = {
                EXEC: "This runs your command in each selected repository. Only use trusted commands.",
                GREP: "This searches tracked files in each selected repository.",
            }.get(operation, "The plan skips dirty, divergent and unpublished worktrees.")
            confirmed = messagebox.askyesno(
                "Run fleet operation",
                f"{verb} in {len(targets)} repository(s)?\n\n{detail}\n\nPer-repository results will be shown here.",
                parent=self,
            )
            if not confirmed:
                return
        self._start(dry_run=False)

    def _start(self, *, dry_run: bool) -> None:
        targets = self._targets()
        if not targets:
            messagebox.showinfo("Fleet operations", "Select at least one repository.", parent=self)
            return
        operation = self._current_operation()
        verb = "Planning" if dry_run else "Running"
        self.app.set_status(f"{verb} {LABELS[operation].lower()} across {len(targets)} repository(s)…")
        try:
            self.app.run_fleet_operation(
                operation,
                targets,
                dry_run=dry_run,
                branch=self.branch.get(),
                argument=self.argument.get(),
                on_done=self._show_report,
            )
        except HANDLED_EXCEPTIONS as exc:
            messagebox.showerror("Fleet operations", str(exc), parent=self)

    def _show_report(self, report, error: str | None) -> None:
        if error:
            self.app.set_status(f"Fleet operation failed: {error}")
            messagebox.showerror("Fleet operations", error, parent=self)
            return
        self.report = report
        self.result_tree.delete(*self.result_tree.get_children())
        for index, result in enumerate(report.results):
            output = result.output.splitlines()[0] if result.output else ""
            self.result_tree.insert(
                "",
                "end",
                iid=str(index),
                values=(result.name, result.action, result.reason, output),
                tags=(result.action,),
            )
        counts = report.summary
        self.summary.set(
            f"{LABELS[report.operation]}: {counts.get('report', 0)} reported, "
            f"{counts.get('planned', 0)} planned, {counts.get('run', 0)} run, "
            f"{counts.get('skipped', 0)} skipped, {counts.get('error', 0)} errors"
        )
        self.app.set_status(f"Fleet {report.operation} complete")
        self.detail.set("Select a result row for full Git output.")

    def _show_detail(self) -> None:
        if not self.report:
            return
        selection = self.result_tree.selection()
        if not selection:
            return
        try:
            index = int(selection[0])
        except ValueError:
            return
        if index < len(self.report.results):
            result = self.report.results[index]
            self.detail.set(result.output or result.reason)

    def _open_selected(self) -> None:
        path = self._selected_path()
        if path:
            self.app.open_repository(path)
            self.lift()

    # ------------------------------------------------------------------ recipes
    def _recipe_names(self) -> list[str]:
        try:
            return [recipe.name for recipe in self.recipes.load()]
        except HANDLED_EXCEPTIONS:
            return []

    def _selected_recipe(self) -> FleetRecipe | None:
        name = self.recipe.get()
        try:
            return next((item for item in self.recipes.load() if item.name == name), None)
        except HANDLED_EXCEPTIONS as exc:
            messagebox.showerror("Fleet recipe", str(exc), parent=self)
            return None

    def _load_recipe(self) -> None:
        recipe = self._selected_recipe()
        if recipe is None:
            messagebox.showinfo("Fleet recipe", "Choose a saved recipe first.", parent=self)
            return
        self.operation.set(LABELS[recipe.operation])
        self.branch.set("")
        self.argument.set("")
        if recipe.operation == CHECKOUT:
            self.branch.set(recipe.argument)
        elif recipe.operation in (EXEC, GREP):
            self.argument.set(recipe.argument)
        self.summary.set(f"Loaded recipe '{recipe.name}'. Press Plan to review it.")

    def _save_recipe(self) -> None:
        name = simpledialog.askstring("Fleet recipe", "Recipe name:", parent=self)
        if not name or not name.strip():
            return
        operation = self._current_operation()
        argument = self.branch.get() if operation == CHECKOUT else self.argument.get()
        recipe = FleetRecipe(
            name.strip(),
            operation,
            argument,
            f"{LABELS[operation]} across selected repositories",
        )
        try:
            self.recipes.upsert(recipe)
        except HANDLED_EXCEPTIONS as exc:
            messagebox.showerror("Fleet recipe", str(exc), parent=self)
            return
        self.recipe_box.configure(values=self._recipe_names())
        self.recipe.set(recipe.name)
        self.app.set_status(f"Saved fleet recipe '{recipe.name}'")

    def _delete_recipe(self) -> None:
        recipe = self._selected_recipe()
        if recipe is None:
            messagebox.showinfo("Fleet recipe", "Choose a saved recipe first.", parent=self)
            return
        try:
            self.recipes.remove(recipe.name)
        except HANDLED_EXCEPTIONS as exc:
            messagebox.showerror("Fleet recipe", str(exc), parent=self)
            return
        self.recipe_box.configure(values=self._recipe_names())
        self.recipe.set("")
        self.app.set_status(f"Deleted fleet recipe '{recipe.name}'")

    def _export_workflow(self) -> None:
        recipe = self._selected_recipe()
        if recipe is None:
            messagebox.showinfo("Fleet recipe", "Choose a saved recipe first.", parent=self)
            return
        target = filedialog.asksaveasfilename(
            parent=self,
            title="Export CI workflow",
            defaultextension=".yml",
            initialfile=f"gcc-{recipe.name.lower().replace(' ', '-')}.yml",
            filetypes=(("YAML", "*.yml *.yaml"), ("All files", "*.*")),
        )
        if not target:
            return
        try:
            Path(target).write_text(self.recipes.to_workflow_yaml(recipe), encoding="utf-8")
        except HANDLED_EXCEPTIONS as exc:
            messagebox.showerror("Fleet recipe", str(exc), parent=self)
            return
        self.app.set_status(f"CI workflow saved to {target}")

    # ------------------------------------------------------------------- export
    def _export(self) -> None:
        if self.report is None:
            messagebox.showinfo("Fleet operations", "Plan or run an operation first.", parent=self)
            return
        target = filedialog.asksaveasfilename(
            parent=self,
            title="Export fleet report",
            defaultextension=".json",
            initialfile=f"fleet-{self.report.operation}.json",
            filetypes=(("JSON", "*.json"), ("All files", "*.*")),
        )
        if not target:
            return
        try:
            Path(target).write_text(self.report.to_json(), encoding="utf-8")
        except HANDLED_EXCEPTIONS as exc:
            messagebox.showerror("Fleet operations", str(exc), parent=self)
            return
        self.app.set_status(f"Fleet report saved to {target}")


__all__ = ["FleetOperationsCenter"]
