"""Guided first-run workspace setup.

The wizard is local-only: it asks where projects live, scans local Git working
trees in a background thread, and stores the chosen root plus default repo.
It never contacts a forge or asks for an account.
"""

from __future__ import annotations
from github_command_center.ui.styles import ui_font

import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

from ..core.error_boundary import HANDLED_EXCEPTIONS
from ..services.workspace_discovery import RepositoryInfo, discover_repositories
from .views.base import HEALTH_COLORS, action_button, card, colors, tree

ONBOARDING_VERSION = 1


class OnboardingDialog(tk.Toplevel):
    """Small, re-openable setup wizard for the unified shell."""

    def __init__(self, app) -> None:
        super().__init__(app)
        self.app = app
        # Let views.base resolve the same live palette the shell is using.
        self.theme = app.theme
        self.title("Set up your workspace")
        self.transient(app)
        self.geometry("860x600")
        self.minsize(720, 480)
        c = colors(self)
        self.configure(bg=c["page"])
        self._events: queue.Queue = queue.Queue()
        self._repositories: list[RepositoryInfo] = []
        self._roots: list[str] = []
        self._build()
        self.after(80, self._poll_events)

    # ----------------------------------------------------------------- build
    def _build(self) -> None:
        c = colors(self)
        wrapper = tk.Frame(self, bg=c["page"])
        wrapper.pack(fill="both", expand=True, padx=18, pady=18)

        intro = card(
            wrapper,
            "Welcome to Git Command Center",
            "No account, token or network is needed. Point GCC at the folder where you keep projects; it will find the Git repositories and show which ones need attention.",
        )
        intro.pack(fill="x")

        chooser = card(
            wrapper,
            "1. Choose a workspace root",
            "GCC scans this folder and its subfolders. Dependency folders are skipped automatically.",
        )
        chooser.pack(fill="x", pady=(10, 0))
        row = tk.Frame(chooser, bg=c["card"])
        row.pack(fill="x", padx=14, pady=(4, 14))
        self.root_var = tk.StringVar(value=self._initial_root())
        entry = tk.Entry(row, textvariable=self.root_var, font=ui_font(10))
        entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Button(row, text="Browse…", command=self._browse).pack(side="left")
        self.scan_button = action_button(row, "Scan", self._scan, primary=True)
        self.scan_button.pack(side="left", padx=(6, 0))
        entry.focus_set()

        results = card(
            wrapper,
            "2. Review your repositories",
            "Ready means clean and up to date. Other states tell you what to do next.",
        )
        results.pack(fill="both", expand=True, pady=(10, 0))
        self.tree = tree(
            results,
            ("repo", "health", "details", "path"),
            {
                "repo": "Repository",
                "health": "Status",
                "details": "Details",
                "path": "Location",
            },
            {"repo": 180, "health": 160, "details": 220, "path": 260},
        )
        for health, color in HEALTH_COLORS.items():
            self.tree.tag_configure(health, foreground=color)
        scrollbar = ttk.Scrollbar(results, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True, padx=(14, 0), pady=(0, 12))
        scrollbar.pack(side="right", fill="y", pady=(0, 12))
        self.status_var = tk.StringVar(value="Choose a root, then select Scan.")
        tk.Label(
            results,
            textvariable=self.status_var,
            bg=c["card"],
            fg=c["muted"],
            font=ui_font(9),
        ).pack(anchor="w", padx=14, pady=(0, 10))

        actions = tk.Frame(wrapper, bg=c["page"])
        actions.pack(fill="x", pady=(12, 0))
        ttk.Button(actions, text="Do this later", command=self._later).pack(side="right", padx=(6, 0))
        action_button(actions, "Finish setup", self._finish, primary=True).pack(side="right")

    # --------------------------------------------------------------- actions
    def _initial_root(self) -> str:
        configured = self.app.prefs.get("workspace_roots") or []
        if configured:
            return str(configured[0])
        roots = self.app._roots()
        return str(roots[0]) if roots else str(Path.home())

    def _current_roots(self) -> list[str]:
        raw = self.root_var.get().strip()
        return [str(Path(raw).expanduser().resolve())] if raw else []

    def _browse(self) -> None:
        chosen = filedialog.askdirectory(
            title="Choose the folder that contains your repositories", parent=self
        )
        if chosen:
            self.root_var.set(chosen)

    def _scan(self) -> None:
        roots = self._current_roots()
        if not roots or not Path(roots[0]).is_dir():
            self.status_var.set("Choose an existing folder first.")
            return
        self._roots = roots
        self.status_var.set(f"Scanning {roots[0]}…")
        self.scan_button.configure(state="disabled")

        def work() -> None:
            try:
                repositories = discover_repositories(roots)
                error = ""
            except HANDLED_EXCEPTIONS as exc:
                repositories = []
                error = str(exc)
            finally:
                self._events.put(("scan", repositories, error))

        threading.Thread(target=work, daemon=True).start()

    def _poll_events(self) -> None:
        if not self.winfo_exists():
            return
        while True:
            try:
                kind, payload, error = self._events.get_nowait()
            except queue.Empty:
                break
            if kind == "scan":
                self._fill(payload, error)
        self.after(80, self._poll_events)

    def _fill(self, repositories: list[RepositoryInfo], error: str) -> None:
        self._repositories = repositories
        for item in self.tree.get_children():
            self.tree.delete(item)
        for repo in repositories:
            self.tree.insert(
                "",
                "end",
                iid=str(repo.path),
                values=(repo.name, repo.health, repo.summary, str(repo.path)),
                tags=(repo.health,),
            )
        self.scan_button.configure(state="normal")
        if error:
            self.status_var.set(f"Scan failed: {error}")
        elif repositories:
            self.status_var.set(
                f"Found {len(repositories)} repositories. Select one as your default, then Finish setup."
            )
            self.tree.selection_set(str(repositories[0].path))
        else:
            self.status_var.set("No repositories found. You can still finish and clone one later.")

    def _selected_path(self) -> str:
        selection = self.tree.selection()
        return selection[0] if selection else ""

    def _finish(self) -> None:
        roots = self._roots or self._current_roots()
        if not roots or not Path(roots[0]).is_dir():
            self.status_var.set("Choose an existing folder first.")
            return
        selected = self._selected_path() or (
            str(self._repositories[0].path) if self._repositories else ""
        )
        changes = {
            "workspace_roots": roots,
            "onboarding_complete": True,
            "onboarding_version": ONBOARDING_VERSION,
        }
        if selected:
            changes["last_repo"] = selected
        self.app.prefs = self.app._preferences.update(**changes)
        self.app.repo = str(self.app.prefs.get("last_repo") or "")
        self.app.portfolio.adopt_discovered(self._repositories, roots)
        self.app._update_repo_label()
        self.app.discover()
        self.app.set_status(
            f"Workspace ready — {len(self._repositories)} repositories found"
        )
        self.app.show_view("home")
        self.destroy()

    def _later(self) -> None:
        changes: dict[str, object] = {
            "onboarding_complete": True,
            "onboarding_version": ONBOARDING_VERSION,
        }
        roots = self._roots or self._current_roots()
        if roots and Path(roots[0]).is_dir():
            changes["workspace_roots"] = roots
        self.app.prefs = self.app._preferences.update(**changes)
        self.app.set_status("Setup saved. Reopen it from Home any time.")
        self.destroy()


class WorkspaceSetupCenter:
    """Command-palette entry point for re-opening the setup wizard."""

    def __init__(self, app, _repo: object = None) -> None:
        self.dialog = app.open_onboarding()


__all__ = ["ONBOARDING_VERSION", "OnboardingDialog", "WorkspaceSetupCenter"]
