"""The command center shell: one window, simple navigation, lazy tools.

Design rules:
- Local Git works with no account, no token and no network.
- Five daily actions are always visible; specialist tools live behind the
  palette and the Tools view.
- Views and centers are created only when used, so startup stays fast as the
  feature count grows.
- Long operations run off the Tk thread and report back through a queue.
"""

from __future__ import annotations

import importlib
import queue
import shutil
import subprocess
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Callable

from .. import __version__
from ..config import load_config
from ..core.command_gateway import git
from ..core.error_boundary import HANDLED_EXCEPTIONS
from ..services.git_service import GitService
from ..services.preferences_service import PreferencesService
from ..services.workspace_discovery import RepositoryInfo, discover_repositories, inspect_repo
from ..providers import ProviderRegistry
from . import command_registry as registry
from .command_palette import CommandPalette
from .repo_picker import RepoPicker
from .styles import CorporateStyleManager
from .views import VIEW_MODULES

NAVIGATION = (
    ("home", "Home", "⌂", "Today's next action"),
    ("changes", "Changes", "✎", "Stage, review and commit"),
    ("history", "History", "◷", "Commits, blame and inspection"),
    ("branches", "Branches", "⑂", "Branches and worktrees"),
    ("sync", "Sync", "⇅", "Fetch, pull and push"),
    ("forge", "Forge", "◉", "Pull requests, Actions, alerts"),
    ("tools", "Tools", "⌘", "Every specialist tool"),
)


class CommandCenterApp(tk.Tk):
    """Unified, local-first desktop shell."""

    def __init__(self):
        super().__init__()
        self._preferences = PreferencesService()
        self.prefs = self._preferences.load()
        self.providers = ProviderRegistry(lambda args: self.external(*args))
        self.providers.load_entry_points()
        self.theme = CorporateStyleManager(self, self.prefs.get("theme_mode", "light"))
        self.repo: str = str(self.prefs.get("last_repo") or "")
        self.repositories: list[RepositoryInfo] = []
        self._views: dict[str, tuple[tk.Frame, object]] = {}
        self._events: queue.Queue = queue.Queue()
        self._status = tk.StringVar(value="Ready — local Git works without an account")
        self._repo_label = tk.StringVar(value=self.repo or "No repository selected")
        self._current_view = "home"
        self._callbacks: list[Callable[[], None]] = []

        self.title(f"Command Center {__version__}")
        self.geometry("1440x860")
        self.minsize(1080, 680)
        self.configure(bg=self.theme.palette["bg"])
        self._build_shell()
        self.bind("<Control-k>", lambda _e: self.open_palette())
        self.bind("<F5>", lambda _e: self.refresh_active())
        for index, (view_id, *_rest) in enumerate(NAVIGATION, start=1):
            if index <= 9:
                self.bind(
                    f"<Control-{index}>",
                    lambda _e, target=view_id: self.show_view(target),
                )
        self.show_view("home")
        self.after(120, self._poll_events)
        self.discover()

    # ---------------------------------------------------------------- shell
    def _build_shell(self) -> None:
        header = tk.Frame(self, bg="#111827", height=68)
        header.pack(fill="x")
        header.pack_propagate(False)
        tk.Label(header, text="GCC", bg="#4f46e5", fg="white", font=("Segoe UI Semibold", 15), width=4).pack(side="left", padx=(14, 10), pady=15)
        title = tk.Frame(header, bg="#111827")
        title.pack(side="left", fill="x", padx=(4, 12))
        tk.Label(title, text="Command Center", bg="#111827", fg="white", font=("Segoe UI Semibold", 16)).pack(anchor="w")
        tk.Label(title, text="Local first · every repository · every tool", bg="#111827", fg="#9ca3af", font=("Segoe UI", 9)).pack(anchor="w")

        self.repo_button = tk.Button(
            header,
            textvariable=self._repo_label,
            command=self.choose_repo,
            bg="#1f2937",
            fg="#e5e7eb",
            activebackground="#374151",
            activeforeground="white",
            relief="flat",
            font=("Segoe UI", 10),
            padx=14,
            pady=8,
            cursor="hand2",
            anchor="w",
        )
        self.repo_button.pack(side="left", fill="x", expand=True, padx=(16, 16))

        ttk.Button(header, text="⌘  Commands  Ctrl+K", command=self.open_palette).pack(side="right", padx=(4, 10), pady=16)
        self.theme_text = tk.StringVar(value=self._theme_button_text())
        self.theme_button = tk.Button(
            header,
            textvariable=self.theme_text,
            command=self.toggle_theme,
            bg="#1f2937",
            fg="#e5e7eb",
            activebackground="#374151",
            activeforeground="white",
            relief="flat",
            font=("Segoe UI", 10),
            padx=12,
            cursor="hand2",
        )
        self.theme_button.pack(side="right", padx=4, pady=16)
        ttk.Button(header, text="Help", command=self.show_help).pack(side="right", padx=4, pady=16)

        body = tk.Frame(self, bg="#eef2f7")
        body.pack(fill="both", expand=True)

        # Left rail: one obvious destination per row. The active row is
        # highlighted and the content area uses real notebook tabs, so a
        # navigation change is visible in two places at once.
        self.nav = tk.Frame(body, bg="#182235", width=228)
        self.nav.pack(side="left", fill="y")
        self.nav.pack_propagate(False)
        tk.Label(self.nav, text="NAVIGATE", bg="#182235", fg="#8fa2bd", font=("Segoe UI Semibold", 9)).pack(anchor="w", padx=18, pady=(20, 8))
        self._nav_buttons: dict[str, tk.Button] = {}
        for view_id, label, icon, hint in NAVIGATION:
            button = tk.Button(
                self.nav,
                text=f"{icon}   {label}",
                command=lambda target=view_id: self.show_view(target),
                anchor="w",
                relief="flat",
                bd=0,
                bg="#182235",
                fg="#d7deea",
                activebackground="#27344a",
                activeforeground="white",
                font=("Segoe UI", 11),
                padx=20,
                pady=12,
                cursor="hand2",
                highlightthickness=0,
                highlightbackground="#182235",
            )
            button.bind("<Enter>", lambda _e, text=hint: self.set_status(text))
            button.bind("<Leave>", lambda _e: self.set_status("Ready"))
            button.pack(fill="x", padx=8, pady=2)
            self._nav_buttons[view_id] = button

        self.favorites_frame = tk.Frame(self.nav, bg="#182235")
        self.favorites_frame.pack(fill="x", pady=(20, 0))
        self._render_favorites()

        self.content = ttk.Notebook(body)
        self.content.pack(side="left", fill="both", expand=True)
        self.content.bind("<<NotebookTabChanged>>", self._on_tab_changed)

        status = tk.Frame(self, bg="#111827", height=28)
        status.pack(fill="x")
        status.pack_propagate(False)
        tk.Label(status, textvariable=self._status, bg="#111827", fg="#cbd5e1", font=("Segoe UI", 9)).pack(side="left", padx=12, pady=5)
        tk.Label(
            status,
            text="Ctrl+K commands   F5 refresh   Ctrl+1..7 navigate",
            bg="#111827",
            fg="#64748b",
            font=("Segoe UI", 8),
        ).pack(side="right", padx=12)

    def _theme_button_text(self) -> str:
        return "☀ Light" if self.theme.get_mode() == "dark" else "🌙 Dark"

    def _render_favorites(self) -> None:
        for child in self.favorites_frame.winfo_children():
            child.destroy()
        tk.Label(self.favorites_frame, text="FAVORITES  (Ctrl+D)", bg="#182235", fg="#72819a", font=("Segoe UI Semibold", 8)).pack(anchor="w", padx=18, pady=(0, 6))
        for command_id in self.prefs.get("favorites", [])[:6]:
            spec = registry.get(command_id)
            if not spec:
                continue
            tk.Button(
                self.favorites_frame,
                text=f"★  {spec.label}",
                command=lambda item=spec: self.launch(item),
                anchor="w",
                relief="flat",
                bd=0,
                bg="#182235",
                fg="#a5b4fc",
                activebackground="#27344a",
                activeforeground="white",
                font=("Segoe UI", 9),
                padx=18,
                pady=5,
                cursor="hand2",
            ).pack(fill="x", padx=8, pady=1)

    # ------------------------------------------------------------ navigation
    @staticmethod
    def _nav_title(view_id: str) -> tuple[str, str]:
        for item_id, label, icon, _hint in NAVIGATION:
            if item_id == view_id:
                return label, icon
        return view_id.title(), "•"

    def show_view(self, view_id: str) -> None:
        if view_id not in VIEW_MODULES:
            return
        if view_id not in self._views:
            label, icon = self._nav_title(view_id)
            tab = ttk.Frame(self.content)
            module = importlib.import_module(VIEW_MODULES[view_id])
            view = module.build(self, tab)
            self.content.add(tab, text=f"{icon}  {label}", sticky="nsew")
            self._views[view_id] = (tab, view)
        tab, view = self._views[view_id]
        self.content.select(tab)
        view.refresh()
        self._set_current_view(view_id)

    def _set_current_view(self, view_id: str) -> None:
        """Update every visible signal that says where the user is."""
        self._current_view = view_id
        label, _icon = self._nav_title(view_id)
        accent = self.theme.palette["accent"]
        for key, button in self._nav_buttons.items():
            active = key == view_id
            button.config(
                bg=accent if active else "#182235",
                fg="white" if active else "#d7deea",
                font=("Segoe UI Semibold" if active else "Segoe UI", 11),
                relief="sunken" if active else "flat",
                highlightbackground=accent if active else "#182235",
                highlightthickness=2 if active else 0,
            )
        self.title(f"Command Center {__version__} — {label}")
        self.set_status(f"{label} view")

    def _on_tab_changed(self, _event=None) -> None:
        """Keep the rail and title in sync when a tab is clicked directly."""
        selected = self.content.select()
        if not selected:
            return
        tab = self.nametowidget(selected)
        for view_id, (frame, _view) in self._views.items():
            if str(frame) == str(tab):
                if view_id != self._current_view:
                    self._set_current_view(view_id)
                break

    def refresh_active(self) -> None:
        view = self._views.get(self._current_view)
        if view:
            view[1].refresh()
        self.discover()
        self.set_status("Refreshed")

    def set_status(self, text: str) -> None:
        self._status.set(text)

    def set_hint(self, _command_id: str) -> None:
        """Reserved for contextual hints; currently a no-op for API stability."""

    # ------------------------------------------------------------------ git
    @property
    def git_service(self) -> GitService | None:
        return GitService(self.repo) if self.repo else None

    def git(self, *args: str) -> str:
        if not self.repo:
            raise RuntimeError("No repository selected.")
        return git(self.repo, *args)

    def run_git(self, *args: str) -> None:
        if not self.repo:
            messagebox.showinfo("No repository", "Choose a repository first.", parent=self)
            return
        self.set_status(f"Running git {' '.join(args[:2])}…")
        repo = self.repo

        def work():
            try:
                output = git(repo, *args)
                self._events.put(("git", args, output, None))
            except HANDLED_EXCEPTIONS as exc:
                self._events.put(("git", args, "", str(exc)))

        threading.Thread(target=work, daemon=True).start()

    def external(self, *args: str) -> str:
        try:
            process = subprocess.run(
                list(map(str, args)),
                cwd=self.repo or None,
                text=True,
                capture_output=True,
                timeout=60,
                encoding="utf-8",
                errors="replace",
            )
            return (process.stdout or process.stderr or "").strip()
        except (OSError, subprocess.SubprocessError) as exc:
            return str(exc)

    def run_provider_call(self, provider, method: str, on_done: Callable, *args) -> None:
        """Run a forge call off the Tk thread and deliver rows back safely.

        Provider calls may reach the network. Calling them during a view
        refresh froze the shell while a CLI waited for authentication or a
        slow server, which made every sidebar button look broken.
        """

        def work():
            try:
                rows = getattr(provider, method)(*args)
                self._events.put(("provider", (on_done, rows), "", None))
            except HANDLED_EXCEPTIONS as exc:
                self._events.put(("provider", (on_done, []), "", str(exc)))

        threading.Thread(target=work, daemon=True).start()

    @staticmethod
    def has_external(name: str) -> bool:
        return shutil.which(name) is not None

    def _poll_events(self) -> None:
        while True:
            try:
                kind, payload, output, error = self._events.get_nowait()
            except queue.Empty:
                break
            if kind == "git":
                command = " ".join(map(str, payload[:2]))
                if error:
                    self.set_status(f"git {command} failed")
                    messagebox.showerror("Git", error, parent=self)
                else:
                    self.set_status(f"git {command} completed")
                self._refresh_loaded_views()
                self.discover()
            elif kind == "discover":
                self.repositories = list(payload)
                self._update_repo_label()
                for callback in self._callbacks:
                    callback()
                self._callbacks.clear()
                self._refresh_loaded_views()
                self.set_status(f"Found {len(self.repositories)} repositories")
            elif kind == "provider":
                callback, rows = payload
                if error:
                    self.set_status(f"Provider call failed: {error}")
                callback(rows)
        self.after(120, self._poll_events)

    def _refresh_loaded_views(self) -> None:
        for _frame, view in self._views.values():
            view.refresh()

    # ---------------------------------------------------------- repositories
    def current_repo(self) -> RepositoryInfo | None:
        if not self.repo:
            return None
        for item in self.repositories:
            if str(item.path) == self.repo:
                return item
        info = inspect_repo(self.repo)
        self.repositories.append(info)
        return info

    def _roots(self) -> list[str]:
        configured = self.prefs.get("workspace_roots") or []
        if configured:
            return [str(item) for item in configured]
        workspace = load_config().get("workspace")
        return [str(workspace)] if workspace else [str(Path.home())]

    def discover(self, callback: Callable[[], None] | None = None) -> None:
        if callback:
            self._callbacks.append(callback)
        roots = self._roots()

        def work():
            try:
                self._events.put(("discover", discover_repositories(roots), "", None))
            except HANDLED_EXCEPTIONS as exc:
                self._events.put(("discover", [], "", str(exc)))

        threading.Thread(target=work, daemon=True).start()

    def _update_repo_label(self) -> None:
        if not self.repo:
            self._repo_label.set("No repository selected")
            return
        info = next((item for item in self.repositories if str(item.path) == self.repo), None)
        if info:
            self._repo_label.set(f"{info.name}   ·   {info.branch or 'detached'}   ·   {info.health}")
        else:
            self._repo_label.set(str(self.repo))

    def choose_repo(self) -> None:
        picker = RepoPicker(
            self,
            self.repositories,
            current=self.repo,
            on_choose=self.open_repository,
        )
        picker.grab_set()

    def open_repository(self, target: RepositoryInfo | str, *, refresh_view: bool = True) -> None:
        path = str(target.path) if isinstance(target, RepositoryInfo) else str(target)
        if not path:
            return
        if not (Path(path) / ".git").exists():
            try:
                git(path, "rev-parse", "--is-inside-work-tree")
            except HANDLED_EXCEPTIONS:
                if not messagebox.askyesno("Initialize repository", "This folder is not a Git repository. Initialize it here?", parent=self):
                    return
                try:
                    git(path, "init")
                except HANDLED_EXCEPTIONS as exc:
                    messagebox.showerror("Initialize", str(exc), parent=self)
                    return
        self.repo = str(Path(path).expanduser().resolve())
        self.prefs = self._preferences.update(last_repo=self.repo)
        self._update_repo_label()
        self.set_status(f"Opened {self.repo}")
        self.discover()
        if refresh_view:
            self.show_view("home")

    # -------------------------------------------------------------- commands
    def open_palette(self) -> None:
        palette = CommandPalette(
            self,
            on_launch=self.launch,
            favorites=self.prefs.get("favorites", []),
            recents=self.prefs.get("recents", []),
            on_favorite=self.on_favorite,
        )
        palette.grab_set()

    def on_favorite(self, command_id: str, favourite: bool) -> None:
        # toggle_favorite returns the favorites list, not the full settings
        # dict. Merge the list back so self.prefs stays a dict for every view.
        self.prefs = {**self.prefs, "favorites": self._preferences.toggle_favorite(command_id)}
        self._render_favorites()
        self._notify_tools()

    def toggle_favorite(self, command_id: str) -> None:
        self.on_favorite(command_id, command_id not in self.prefs.get("favorites", []))

    def _notify_tools(self) -> None:
        view = self._views.get("tools")
        if view:
            view[1].refresh()

    def launch(self, spec: registry.CommandSpec | str) -> None:
        command = registry.get(spec) if isinstance(spec, str) else spec
        if command is None:
            return
        if not command.available():
            messagebox.showwarning("Tool unavailable", command.unavailable_reason(), parent=self)
            return
        # remember_command returns the recents list, not the full settings
        # dict. Keep self.prefs a dict or later view renders will crash.
        self.prefs = {**self.prefs, "recents": self._preferences.remember_command(command.id)}
        try:
            if command.module.startswith("github_command_center.features.domains"):
                importlib.import_module("github_command_center.local_git_gui")
            factory = command.resolve()
            if command.id == "update":
                factory(self, self.repo, __version__)
            else:
                factory(self, self.repo)
            self.set_status(f"Opened {command.label}")
        except (*HANDLED_EXCEPTIONS, tk.TclError) as exc:
            messagebox.showerror(
                "Could not open tool",
                f"{command.label} could not be opened.\n\n{exc}",
                parent=self,
            )

    # --------------------------------------------------------------- settings
    def toggle_theme(self) -> None:
        mode = self.theme.toggle_theme()
        self.prefs = self._preferences.update(theme_mode=mode)
        self.theme_text.set(self._theme_button_text())
        self.configure(bg=self.theme.palette["bg"])
        self.show_view(self._current_view)
        self.set_status(f"Appearance: {mode} (saved)")

    def show_help(self) -> None:
        messagebox.showinfo(
            "Command Center",
            "Local Git works without any account.\n\n"
            "Ctrl+K  search every tool\n"
            "F5      refresh\n"
            "Ctrl+1…7 switch views\n"
            "Ctrl+D  favorite a tool in the palette\n\n"
            "Everything you see is on your machine. Forge features use the GitHub CLI when installed.",
            parent=self,
        )


def main() -> None:
    CommandCenterApp().mainloop()
