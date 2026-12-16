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
import re
import shutil
import subprocess
import threading
import tkinter as tk
from functools import partial
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk
from typing import Callable

from .. import __version__
from ..config import load_config
from ..core.command_gateway import git
from ..core.error_boundary import HANDLED_EXCEPTIONS
from ..services.fleet_operations_service import FleetOperationsService
from ..services.agent_attribution_service import AgentAttributionService
from ..services.agent_config_service import AgentConfigService
from ..services.agent_prompt_service import AgentPromptService
from ..services.agent_session_service import AgentSessionService
from ..services.fleet_recipes_service import FleetRecipeService
from ..services.forge_alerts_service import ForgeAlertsService
from ..services.git_service import GitService
from ..services.mcp_audit_service import McpAuditService
from ..services.portfolio_dashboard_service import PortfolioDashboardService
from ..services.preferences_service import PreferencesService
from ..services.provider_connections_service import ProviderConnectionsService
from ..services.task_workspace_service import TaskWorkspaceService
from ..services.workspace_discovery import RepositoryInfo, discover_repositories, inspect_repo
from ..services.workspace_health_service import WorkspaceHealthService
from .views.base import BaseView
from ..services.workspace_profile_service import (
    WorkspaceProfile,
    WorkspaceProfileService,
    normalize_repository_path,
    resolved_repository_path,
)
from ..providers import ProviderRegistry
from . import command_registry as registry
from .command_palette import CommandPalette
from .onboarding import ONBOARDING_VERSION, OnboardingDialog
from .repo_picker import RepoPicker
from .styles import CorporateStyleManager, set_font_scale, ui_font
from .views import VIEW_MODULES

NAVIGATION = (
    ("home", "Home", "⌂", "Today's next action"),
    ("changes", "Changes", "✎", "Stage, review and commit"),
    ("history", "History", "↻", "Commits, blame and inspection"),
    ("branches", "Branches", "⑂", "Branches and worktrees"),
    ("sync", "Sync", "⇅", "Fetch, pull and push"),
    ("forge", "Forge", "◉", "Pull requests, Actions, alerts"),
    ("tools", "Tools", "⌘", "Every specialist tool"),
)


class CommandCenterApp(tk.Tk):
    """Unified, local-first desktop shell."""

    def __init__(self, *, auto_onboard: bool = True):
        super().__init__()
        self._preferences = PreferencesService()
        self.prefs = self._preferences.load()
        self.portfolio = PortfolioDashboardService(
            cache_path=self._preferences.path.parent / ".gccc-portfolio.json"
        )
        self.fleet = FleetOperationsService()
        self.task_workspaces = TaskWorkspaceService()
        self.alerts = ForgeAlertsService()
        self.agent_configs = AgentConfigService()
        self.agent_attribution = AgentAttributionService()
        self.agent_prompts = AgentPromptService(
            self._preferences.path.parent / ".gccc-agent-prompts.json"
        )
        self.agent_sessions = AgentSessionService(
            extra_roots=self.prefs.get("agent_log_roots") or ()
        )
        self.mcp_audit = McpAuditService(
            self._preferences.path.parent / ".gccc-mcp-audit.jsonl"
        )
        self.fleet_recipes = FleetRecipeService(
            self._preferences.path.parent / ".gccc-fleet-recipes.json"
        )
        self.profiles = WorkspaceProfileService(self._preferences.path.parent)
        self.profile_health = WorkspaceHealthService()
        self.providers = ProviderRegistry(lambda args: self.external(*args))
        self.connections = ProviderConnectionsService(
            self._preferences.path.parent / ".gccc-providers.json"
        )
        self.connections.apply(self.providers)
        self.providers.load_entry_points()
        # Apply the font scale before the theme manager configures ttk
        # styles, so buttons/trees use scaled sizes from the first frame.
        try:
            _scale = float(self.prefs.get("font_scale") or 1.0)
        except (TypeError, ValueError):
            _scale = 1.0
        if self.prefs.get("large_text"):
            _scale = max(_scale, 1.25)
        set_font_scale(_scale)
        self.theme = CorporateStyleManager(self, self.prefs.get("theme_mode", "light"))
        self._apply_accessibility_prefs(initial=True)
        self.repo: str = str(self.prefs.get("last_repo") or "")
        self.repositories: list[RepositoryInfo] = []
        self._views: dict[str, tuple[tk.Frame, BaseView]] = {}
        self._events: queue.Queue = queue.Queue()
        self._status = tk.StringVar(value="Ready — local Git works without an account")
        self._repo_label = tk.StringVar(value=self.repo or "No repository selected")
        self._profile_label = tk.StringVar()
        self._current_view = "home"
        self._callbacks: list[Callable[[], None]] = []
        self._launch_windows: dict[str, tk.Misc] = {}

        self.title(f"Command Center {__version__}")
        self.geometry("1440x860")
        self.minsize(1080, 680)
        self.configure(bg=self.theme.palette["bg"])
        self._build_shell()
        self.bind("<Control-k>", lambda _e: self.open_palette())
        self.bind("<Control-t>", lambda _e: self.cycle_theme())
        self.bind("<F5>", lambda _e: self.refresh_active())
        for index, (view_id, *_rest) in enumerate(NAVIGATION, start=1):
            if index <= 9:
                self.bind(
                    f"<Control-{index}>",
                    partial(self._open_view_event, view_id=view_id),
                )
        self.show_view("home")
        self.after(120, self._poll_events)
        self.discover()
        if auto_onboard and self._needs_onboarding():
            self.after_idle(self.open_onboarding)

    # ---------------------------------------------------------------- shell
    def _build_shell(self) -> None:
        palette = self.theme.palette
        header = tk.Frame(self, bg=palette["nav_bg"], height=68)
        self._header = header
        header.pack(fill="x")
        header.pack_propagate(False)
        self._logo = tk.Label(
            header,
            text="GCC",
            bg=palette["header_accent"],
            fg=palette["nav_active_fg"],
            font=ui_font(15, semibold=True),
            width=3,
        )
        self._logo.pack(side="left", padx=(14, 10), pady=15)
        title = tk.Frame(header, bg=palette["nav_bg"])
        self._title_frame = title
        title.pack(side="left", fill="x", padx=(4, 12))
        self._app_title = tk.Label(
            title,
            text="Command Center",
            bg=palette["nav_bg"],
            fg=palette["nav_active_fg"],
            font=ui_font(16, semibold=True),
        )
        self._app_title.pack(anchor="w")
        self._app_subtitle = tk.Label(
            title,
            text="Local first · no account",
            bg=palette["nav_bg"],
            fg=palette["nav_muted"],
            font=ui_font(9),
        )
        self._app_subtitle.pack(anchor="w")

        self.repo_button = tk.Button(
            header,
            textvariable=self._repo_label,
            command=self.choose_repo,
            bg=palette["nav_card"],
            fg=palette["nav_text"],
            activebackground=palette["nav_hover"],
            activeforeground=palette["nav_active_fg"],
            relief="flat",
            font=ui_font(10),
            padx=10,
            pady=8,
            cursor="hand2",
            anchor="w",
        )
        self.repo_button.pack(side="left", fill="x", expand=True, padx=(16, 8))

        self.profile_button = tk.Menubutton(
            header,
            textvariable=self._profile_label,
            bg=palette["nav_card"],
            fg=palette["nav_text"],
            activebackground=palette["nav_hover"],
            activeforeground=palette["nav_active_fg"],
            relief="flat",
            font=ui_font(10),
            padx=8,
            pady=8,
            cursor="hand2",
            direction="below",
        )
        self._profile_menu = tk.Menu(
            self.profile_button,
            tearoff=0,
            bg=palette["card_bg"],
            fg=palette["text"],
            activebackground=palette["accent"],
            activeforeground=palette["nav_active_fg"],
        )
        self.profile_button.configure(menu=self._profile_menu)
        self.profile_button.pack(side="left", padx=(0, 8), pady=8)
        self._render_profile_menu()

        commands_button = ttk.Button(header, text="Commands", command=self.open_palette, width=12)
        self.theme_text = tk.StringVar(value=self._theme_button_text())
        self.theme_button = tk.Button(
            header,
            textvariable=self.theme_text,
            command=self.cycle_theme,
            bg=palette["nav_card"],
            fg=palette["nav_text"],
            activebackground=palette["nav_hover"],
            activeforeground=palette["nav_active_fg"],
            relief="flat",
            font=ui_font(10),
            padx=8,
            cursor="hand2",
        )
        help_button = ttk.Button(header, text="Help", command=self.show_help)
        # Right-pack stacks from the edge inward: pack Help first so the
        # visual order matches tab order (Commands | Theme | Help), with
        # uniform vertical padding so the cluster aligns with the rest.
        help_button.pack(side="right", padx=(4, 10), pady=8)
        self.theme_button.pack(side="right", padx=4, pady=8)
        commands_button.pack(side="right", padx=4, pady=8)

        body = tk.Frame(self, bg=self.theme.palette["bg"])
        self._body = body
        body.pack(fill="both", expand=True)

        # Left rail: one obvious destination per row. The active row is
        # highlighted and the content area shows exactly that view.
        palette = self.theme.palette
        self.nav = tk.Frame(body, bg=palette["nav_bg"], width=228)
        self.nav.pack(side="left", fill="y")
        self.nav.pack_propagate(False)
        self._nav_label = tk.Label(
            self.nav,
            text="NAVIGATE",
            bg=palette["nav_bg"],
            fg=palette["nav_muted"],
            font=ui_font(9, semibold=True),
        )
        self._nav_label.pack(anchor="w", padx=18, pady=(20, 0))
        self._nav_hint = tk.Label(
            self.nav,
            text="Hover a view for details.",
            bg=palette["nav_bg"],
            fg=palette["nav_muted"],
            font=ui_font(8),
        )
        self._nav_hint.pack(anchor="w", padx=18, pady=(2, 8))
        self._nav_buttons: dict[str, tk.Button] = {}
        for view_id, label, icon, hint in NAVIGATION:
            button = tk.Button(
                self.nav,
                text=f"{icon}   {label}",
                command=partial(self.show_view, view_id),
                anchor="w",
                relief="flat",
                bd=0,
                bg=palette["nav_bg"],
                fg=palette["nav_text"],
                activebackground=palette["nav_hover"],
                activeforeground=palette["nav_active_fg"],
                font=ui_font(11),
                padx=20,
                pady=12,
                cursor="hand2",
                highlightthickness=0,
                highlightbackground=palette["nav_bg"],
            )
            button.bind("<Enter>", partial(self._hint_event, hint))
            button.bind("<Leave>", self._clear_hint_event)
            button.bind("<FocusIn>", partial(self._hint_event, hint))
            button.bind("<FocusOut>", self._clear_hint_event)
            button.pack(fill="x", padx=8, pady=2)
            self._nav_buttons[view_id] = button

        self.favorites_frame = tk.Frame(self.nav, bg=palette["nav_bg"])
        self.favorites_frame.pack(fill="x", pady=(20, 0))
        self._render_favorites()

        self.content = tk.Frame(body, bg=palette["bg"])
        self.content.pack(side="left", fill="both", expand=True)

        status = tk.Frame(self, bg=palette["nav_bg"], height=28)
        self._status_frame = status
        status.pack(fill="x")
        status.pack_propagate(False)
        self._status_label = tk.Label(
            status,
            textvariable=self._status,
            bg=palette["nav_bg"],
            fg=palette["nav_text"],
            font=ui_font(9),
        )
        self._status_label.pack(side="left", padx=12, pady=5)
        self._shortcut_label = tk.Label(
            status,
            text="Ctrl+K commands   F5 refresh   Ctrl+1..7 views   Ctrl+T theme",
            bg=palette["nav_bg"],
            fg=palette["nav_muted"],
            font=ui_font(8),
        )
        self._shortcut_label.pack(side="right", padx=12)

    def _theme_button_text(self) -> str:
        return f"◐ Theme: {self.theme.label}"

    def _apply_shell_theme(self) -> None:
        """Repaint every role-coloured shell widget after a theme change."""
        palette = self.theme.palette
        self.configure(bg=palette["bg"])
        self._body.configure(bg=palette["bg"])
        self.content.configure(bg=palette["bg"])
        for frame, _view in self._views.values():
            try:
                frame.configure(bg=palette["bg"])
            except tk.TclError:
                pass
        for widget in (self._header, self._status_frame, self.nav, self.favorites_frame, self._title_frame):
            widget.configure(bg=palette["nav_bg"])
        self._logo.configure(bg=palette["header_accent"], fg=palette["nav_active_fg"])
        self._app_title.configure(fg=palette["nav_active_fg"])
        self._app_subtitle.configure(fg=palette["nav_muted"])
        self._nav_label.configure(fg=palette["nav_muted"])
        self._nav_hint.configure(fg=palette["nav_muted"])
        for button in (self.repo_button, self.profile_button, self.theme_button):
            button.configure(
                bg=palette["nav_card"],
                fg=palette["nav_text"],
                activebackground=palette["nav_hover"],
                activeforeground=palette["nav_active_fg"],
            )
        self._profile_menu.configure(
            bg=palette["card_bg"],
            fg=palette["text"],
            activebackground=palette["accent"],
            activeforeground=palette["nav_active_fg"],
        )
        for button in self._nav_buttons.values():
            button.configure(
                bg=palette["nav_bg"],
                fg=palette["nav_text"],
                activebackground=palette["nav_hover"],
                activeforeground=palette["nav_active_fg"],
                highlightbackground=palette["nav_bg"],
            )
        self._status_label.configure(fg=palette["nav_text"])
        self._shortcut_label.configure(fg=palette["nav_muted"])
        self._render_favorites()
        self._set_current_view(self._current_view)

    # ------------------------------------------------------------- profiles
    def _render_profile_menu(self) -> None:
        """Rebuild the quick workspace menu from the local profile file."""
        try:
            if not self.winfo_exists() or not self._profile_menu.winfo_exists():
                return
        except tk.TclError:
            return
        profiles = list(self.profiles.load())
        menu = self._profile_menu
        menu.delete(0, "end")
        menu.add_command(label="Save current workspace…", command=self.save_current_profile)
        menu.add_command(label="Manage workspaces…", command=self.open_profile_manager)
        if profiles:
            menu.add_separator()
            for profile in profiles:
                label = f"{profile.name}  ·  {Path(profile.repository).name}"
                if profile.branch:
                    label += f"  @ {profile.branch}"
                menu.add_command(
                    label=label,
                    command=partial(self.open_profile, profile),
                )
        active = self._profile_for_current_repo()
        self._profile_label.set(f"★ {active.name}" if active else "★ Profiles")

    def _profile_for_current_repo(self) -> WorkspaceProfile | None:
        if not self.repo:
            return None
        current = normalize_repository_path(self.repo)
        return next(
            (
                item
                for item in self.profiles.load()
                if normalize_repository_path(item.repository) == current
            ),
            None,
        )

    def open_profile_manager(self):
        """Open the manager and refresh the quick menu when it closes."""
        window = self.launch("workspaces")
        if window is None:
            return None
        window.bind(
            "<Destroy>",
            lambda event: self._profile_manager_closed(event, window),
            add="+",
        )
        return window

    def _profile_manager_closed(self, event, window) -> None:
        if event.widget is not window:
            return
        self._render_profile_menu()

    def save_current_profile(self) -> None:
        """Save the selected repository and branch as a local named context."""
        if not self._valid_repo():
            messagebox.showinfo("Workspace profiles", "Choose a valid Git repository first.", parent=self)
            return
        name = simpledialog.askstring("Workspace profile", "Profile name:", parent=self)
        if not name or not name.strip():
            return
        try:
            branch = git(self.repo, "branch", "--show-current").strip()
        except HANDLED_EXCEPTIONS:
            branch = ""
        note = simpledialog.askstring("Workspace profile", "Optional note:", parent=self) or ""
        self.profiles.upsert(
            WorkspaceProfile(
                name.strip(), resolved_repository_path(self.repo), branch, note.strip()
            )
        )
        self._render_profile_menu()
        self.set_status(f"Saved workspace profile: {name.strip()}")

    def open_profile(self, profile: WorkspaceProfile) -> None:
        """Open a saved repository context without adding a navigation view."""
        plan = self.profile_health.open_plan(profile)
        if not plan.allowed:
            messagebox.showerror("Workspace profile", plan.message, parent=self)
            return
        if plan.confirmation and not messagebox.askyesno(
            "Workspace profile", plan.confirmation, parent=self
        ):
            return
        self.open_repository(profile.repository, refresh_view=False)
        self.show_view("home")
        if plan.switch:
            self.set_status(plan.message)
            self.run_git("switch", profile.branch)
        else:
            self.set_status(plan.message)

    def _render_favorites(self) -> None:
        for child in self.favorites_frame.winfo_children():
            child.destroy()
        palette = self.theme.palette
        tk.Label(self.favorites_frame, text="FAVORITES", bg=palette["nav_bg"], fg=palette["nav_muted"], font=ui_font(8, semibold=True)).pack(anchor="w", padx=18, pady=(0, 6))
        for command_id in self.prefs.get("favorites", [])[:6]:
            spec = registry.get(command_id)
            if not spec:
                continue
            tk.Button(
                self.favorites_frame,
                text=f"★  {spec.label}",
                command=partial(self.launch, spec),
                anchor="w",
                relief="flat",
                bd=0,
                bg=palette["nav_bg"],
                fg=palette["nav_text"],
                activebackground=palette["nav_hover"],
                activeforeground=palette["nav_active_fg"],
                font=ui_font(9),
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
            tab = tk.Frame(self.content, bg=self.theme.palette["bg"])
            module = importlib.import_module(VIEW_MODULES[view_id])
            view = module.build(self, tab)
            self._views[view_id] = (tab, view)
        tab, view = self._views[view_id]
        # One navigation system: the rail owns selection, and the content
        # area simply shows that view with consistent page padding.
        self._current_view = view_id
        for frame, _view in self._views.values():
            frame.pack_forget()
        tab.pack(fill="both", expand=True, padx=10, pady=10)
        view.apply_theme()
        self._set_current_view(view_id)

    def _set_current_view(self, view_id: str) -> None:
        """Update every visible signal that says where the user is."""
        self._current_view = view_id
        label, _icon = self._nav_title(view_id)
        accent = self.theme.palette["accent"]
        for key, button in self._nav_buttons.items():
            active = key == view_id
            button.config(
                bg=accent if active else self.theme.palette["nav_bg"],
                fg=self.theme.palette["nav_active_fg"] if active else self.theme.palette["nav_text"],
                font=ui_font(11, semibold=active),
                relief="sunken" if active else "flat",
                highlightbackground=accent if active else self.theme.palette["nav_bg"],
                highlightthickness=2 if active else 0,
            )
        self.title(f"Command Center {__version__} — {label}")
        self.set_status(f"{label} view")

    def refresh_active(self) -> None:
        view = self._views.get(self._current_view)
        if view:
            view[1].refresh()
        self.discover()
        self.set_status("Refreshed")

    def set_status(self, text: str) -> None:
        self._status.set(text)

    def _show_hint(self, text: str) -> None:
        self._status_before_hint = self._status.get()
        self._status.set(text)

    def _clear_hint(self) -> None:
        self._status.set(getattr(self, "_status_before_hint", "Ready"))

    def _hint_event(self, text: str, _event: tk.Event | None = None) -> None:
        """Bind-friendly wrapper: show a hint on hover/focus."""
        self._show_hint(text)

    def _clear_hint_event(self, _event: tk.Event | None = None) -> None:
        """Bind-friendly wrapper: clear a hover/focus hint."""
        self._clear_hint()

    def _open_view_event(self, _event: tk.Event, view_id: str) -> None:
        """Bind-friendly wrapper for keyboard view shortcuts."""
        self.show_view(view_id)

    def set_hint(self, command_id: str) -> None:
        """Show a short contextual hint for the suggested next command."""
        spec = registry.get(command_id)
        if spec and spec.help:
            self._status_before_hint = spec.help

    # ------------------------------------------------------------------ git
    @property
    def git_service(self) -> GitService | None:
        return GitService(self.repo) if self.repo else None

    def git(self, *args: str) -> str:
        if not self.repo:
            raise RuntimeError("No repository selected.")
        return git(self.repo, *args)

    def _valid_repo(self) -> bool:
        """Guard against running Git in the application's own directory."""
        if not self.repo or not Path(self.repo).is_dir():
            return False
        if (Path(self.repo) / ".git").exists():
            return True
        try:
            return git(self.repo, "rev-parse", "--is-inside-work-tree").strip() == "true"
        except HANDLED_EXCEPTIONS:
            return False

    def run_git(self, *args: str) -> None:
        if not self._valid_repo():
            messagebox.showinfo("No repository", "Choose a valid Git repository first.", parent=self)
            return
        if args and args[0] == "push" and self.prefs.get("confirm_destructive", True):
            repo = self.current_repo()
            target = f"to {repo.name}" if repo else f"in {Path(self.repo).name}"
            if not messagebox.askyesno(
                "Push commits",
                f"Push your commits {target}?\n\nFetch first if you are unsure what changed on the remote.",
                parent=self,
            ):
                return
        self.set_status(f"Running git {' '.join(args[:2])}…")
        repo_path = self.repo

        def work():
            output = ""
            error = "Unexpected error"
            try:
                output = git(repo_path, *args)
                error = None
            except HANDLED_EXCEPTIONS as exc:
                error = str(exc)
            finally:
                # Always deliver an event so the UI never stays on "Running…".
                self._events.put(("git", args, output, error))

        threading.Thread(target=work, daemon=True).start()

    def external(self, *args: str) -> str:
        """Run a forge CLI and fail loudly when it cannot complete.

        Providers treat malformed output as "no rows", so returning stderr as
        a successful result used to turn an authentication error into a quiet
        "No pull requests found" message.
        """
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
        except (OSError, subprocess.SubprocessError) as exc:
            raise RuntimeError(f"Could not run {args[0]}: {exc}") from exc
        if process.returncode != 0:
            detail = (process.stderr or process.stdout or "").strip() or f"exit code {process.returncode}"
            raise RuntimeError(f"{args[0]} failed: {detail}")
        return (process.stdout or "").strip()

    def _run_background(self, kind: str, work: Callable[[], object], on_done: Callable | None, *, default=None) -> None:
        """Run ``work`` off the Tk thread and post ``(on_done, result)`` back.

        Every provider/agent/fleet operation shares this shape; the poll
        loop dispatches by ``kind``. Failures are delivered, never raised
        on the worker thread.
        """

        def runner():
            result = default
            error = "Unexpected error"
            try:
                result = work()
                error = None
            except HANDLED_EXCEPTIONS as exc:
                error = str(exc)
            finally:
                self._events.put((kind, (on_done, result), "", error))

        threading.Thread(target=runner, daemon=True).start()

    def run_provider_call(self, provider, method: str, on_done: Callable, *args) -> None:
        """Run a forge call off the Tk thread and deliver rows back safely.

        Provider calls may reach the network. Calling them during a view
        refresh froze the shell while a CLI waited for authentication or a
        slow server, which made every sidebar button look broken.
        """
        self._run_background(
            "provider",
            lambda: getattr(provider, method)(*args),
            on_done,
            default=[],
        )

    def run_fleet_operation(
        self,
        operation: str,
        repositories: list,
        *,
        dry_run: bool = True,
        branch: str = "",
        argument: str = "",
        on_done: Callable | None = None,
    ) -> None:
        """Run a reviewed fleet plan off the Tk thread, then post its report."""
        self._run_background(
            "fleet",
            lambda: self.fleet.run(
                operation, repositories, dry_run=dry_run, branch=branch, argument=argument
            ),
            on_done,
        )

    def run_task_workspace(
        self,
        action: Callable[[], object],
        on_done: Callable | None = None,
    ) -> None:
        """Plan or create a task workspace off the Tk thread."""
        self._run_background("task-workspace", action, on_done)

    def run_forge_alerts(self, on_done: Callable, *, limit: int = 25) -> None:
        """Collect forge alerts only when asked, off the Tk thread."""
        self._run_background(
            "alerts",
            lambda: self.alerts.collect(self.providers.available_forges(), limit=limit),
            on_done,
        )

    def run_agent_scan(
        self,
        action: Callable[[], object],
        on_done: Callable | None = None,
    ) -> None:
        """Scan local agent configuration off the Tk thread."""
        self._run_background("agent-scan", action, on_done)

    def run_agent_analysis(
        self,
        action: Callable[[], object],
        on_done: Callable | None = None,
    ) -> None:
        """Analyze local commit attribution off the Tk thread."""
        self._run_background("agent-analysis", action, on_done)

    def run_agent_session_scan(
        self,
        action: Callable[[], object],
        on_done: Callable | None = None,
    ) -> None:
        """Read local agent logs off the Tk thread."""
        self._run_background("agent-session-scan", action, on_done)

    def run_mcp_audit_read(
        self,
        action: Callable[[], object],
        on_done: Callable | None = None,
    ) -> None:
        """Read the local MCP audit log off the Tk thread."""
        self._run_background("mcp-audit", action, on_done)

    def run_git_text(self, args, on_done: Callable | None = None) -> None:
        """Run a read-only git command off the Tk thread, deliver its text."""
        repo = self.repo
        self._run_background("git-text", lambda: git(repo, *args), on_done, default="")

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
                # Let the active view know which command just finished. This
                # avoids clearing a freshly typed commit message on the next
                # unrelated discovery refresh.
                self._git_completion_for_refresh = tuple(map(str, payload[:2])) if not error else None
                self._refresh_active_view()
                self._git_completion_for_refresh = None
                self.discover()
            elif kind == "discover":
                if error:
                    self.set_status(f"Workspace discovery failed: {error}")
                else:
                    self.repositories = list(payload)
                    self.set_status(f"Found {len(self.repositories)} repositories")
                    try:
                        self.portfolio.adopt_discovered(self.repositories, self._roots())
                    except HANDLED_EXCEPTIONS as exc:
                        self.set_status(f"Portfolio refresh failed: {exc}")
                self._update_repo_label()
                for callback in self._callbacks:
                    callback()
                self._callbacks.clear()
                view = self._views.get(self._current_view)
                if view and getattr(view[1], "refreshes_on_discovery", False):
                    view[1].apply_theme()
            elif kind == "clone":
                if error:
                    messagebox.showerror("Clone repository", error, parent=self)
                    self.set_status("Clone failed")
                else:
                    self.set_status("Clone completed")
                    self.open_repository(payload)
            elif kind == "provider":
                callback, rows = payload
                if error:
                    self.set_status(f"Provider call failed: {error}")
                callback(rows, error)
            elif kind == "fleet":
                callback, report = payload
                if error:
                    self.set_status(f"Fleet operation failed: {error}")
                elif report is not None:
                    self.set_status(f"Fleet {report.operation} complete")
                if callback:
                    callback(report, error)
            elif kind == "task-workspace":
                callback, report = payload
                if error:
                    self.set_status(f"Task workspace failed: {error}")
                elif report is not None:
                    self.set_status("Task workspace ready")
                if callback:
                    callback(report, error)
            elif kind == "alerts":
                callback, report = payload
                if error:
                    self.set_status(f"Forge alerts failed: {error}")
                elif report is not None:
                    self.set_status(report.summary)
                if callback:
                    callback(report, error)
            elif kind == "agent-scan":
                callback, report = payload
                if error:
                    self.set_status(f"Agent scan failed: {error}")
                elif report is not None:
                    self.set_status(getattr(report, "summary", "Agent scan complete"))
                if callback:
                    callback(report, error)
            elif kind == "agent-analysis":
                callback, report = payload
                if error:
                    self.set_status(f"Agent analysis failed: {error}")
                elif report is not None:
                    self.set_status(getattr(report, "summary", "Agent analysis complete"))
                if callback:
                    callback(report, error)
            elif kind == "agent-session-scan":
                callback, report = payload
                if error:
                    self.set_status(f"Agent session scan failed: {error}")
                elif report is not None:
                    self.set_status(getattr(report, "summary", "Agent session scan complete"))
                if callback:
                    callback(report, error)
            elif kind == "git-text":
                callback, value = payload
                if error:
                    self.set_status(f"Git failed: {error}")
                if callback:
                    callback(value, error)
            elif kind == "mcp-audit":
                callback, report = payload
                if error:
                    self.set_status(f"MCP audit read failed: {error}")
                elif report is not None:
                    self.set_status(getattr(report, "summary", "MCP audit log read"))
                if callback:
                    callback(report, error)
        self.after(120, self._poll_events)

    def _refresh_active_view(self) -> None:
        view = self._views.get(self._current_view)
        if view:
            view[1].apply_theme()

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
            repositories: list[RepositoryInfo] = []
            error = "Unexpected error"
            try:
                repositories = discover_repositories(roots)
                error = None
            except HANDLED_EXCEPTIONS as exc:
                error = str(exc)
            finally:
                self._events.put(("discover", repositories, "", error))

        threading.Thread(target=work, daemon=True).start()

    def _update_repo_label(self) -> None:
        if not self.repo:
            self._repo_label.set("No repository selected")
            return
        info = next(
            (
                item
                for item in self.repositories
                if normalize_repository_path(str(item.path)) == normalize_repository_path(self.repo)
            ),
            None,
        )
        if info:
            self._repo_label.set(f"{info.name}   ·   {info.branch or 'detached'}   ·   {info.health}")
        else:
            # Short label keeps the header from overflowing; the full path
            # is shown in the status line when a repository opens.
            self._repo_label.set(Path(self.repo).name or str(self.repo))
        active = self._profile_for_current_repo()
        self._profile_label.set(f"★ {active.name}" if active else "★ Profiles")

    def _needs_onboarding(self) -> bool:
        completed = bool(self.prefs.get("onboarding_complete"))
        version = self.prefs.get("onboarding_version", 0)
        return not completed or str(version) != str(ONBOARDING_VERSION)

    def open_onboarding(self) -> OnboardingDialog:
        """Open the local-only workspace setup wizard."""
        dialog = OnboardingDialog(self)
        dialog.lift()
        return dialog

    def open_forge_connections(self, provider_id: str = ""):
        """Open local connection settings; never signs in or calls a forge."""
        from .forge_connections import ForgeConnectionDialog

        dialog = ForgeConnectionDialog(self, provider_id)
        dialog.lift()
        return dialog

    def choose_repo(self) -> None:
        picker = RepoPicker(
            self,
            self.repositories,
            current=self.repo,
            on_choose=self.open_repository,
            on_clone=self.clone_repository,
        )
        picker.grab_set()

    def clone_repository(self) -> None:
        """Clone a Git URL into a folder chosen by the user, then open it."""
        url = simpledialog.askstring("Clone repository", "Git URL or local path:", parent=self)
        if not url or not url.strip():
            return
        url = url.strip()
        parent = filedialog.askdirectory(title="Choose the parent folder", parent=self)
        if not parent:
            return
        name = url.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]
        if name.endswith(".git"):
            name = name[:-4]
        if not name or not re.match(r"^[A-Za-z0-9._-]+$", name):
            name = "repository"
        target = Path(parent) / name
        if target.exists():
            messagebox.showerror("Clone repository", f"{target} already exists.", parent=self)
            return
        self.set_status(f"Cloning {name}…")

        def work():
            error = "Unexpected error"
            try:
                git(parent, "clone", url, str(target))
                error = None
            except HANDLED_EXCEPTIONS as exc:
                error = str(exc)
            finally:
                self._events.put(("clone", "" if error else str(target), "", error))

        threading.Thread(target=work, daemon=True).start()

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
        resolved = str(Path(path).expanduser().resolve())
        if resolved != self.repo:
            self._close_launch_windows()
        self.repo = resolved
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

    def _close_launch_windows(self) -> None:
        """Close tracked tool windows (their repository is now stale)."""
        for window in list(self._launch_windows.values()):
            try:
                if window.winfo_exists():
                    window.destroy()
            except tk.TclError:
                pass
        self._launch_windows.clear()

    def launch(self, spec: registry.CommandSpec | str) -> tk.Misc | None:
        command = registry.get(spec) if isinstance(spec, str) else spec
        if command is None:
            return None
        if command.capability == "repo" and not self._valid_repo():
            if messagebox.askyesno(
                "Choose a repository",
                f"{command.label} needs a repository. Choose one now?",
                parent=self,
            ):
                self.choose_repo()
            return None
        if not command.available():
            messagebox.showwarning("Tool unavailable", command.unavailable_reason(), parent=self)
            return None
        # remember_command returns the recents list, not the full settings
        # dict. Keep self.prefs a dict or later view renders will crash.
        self.prefs = {**self.prefs, "recents": self._preferences.remember_command(command.id)}
        existing = self._launch_windows.get(command.id)
        if existing is not None:
            try:
                if existing.winfo_exists():
                    existing.lift()
                    existing.focus_force()
                    self.set_status(f"{command.label} is already open")
                    return existing
            except tk.TclError:
                pass
            self._launch_windows.pop(command.id, None)
        window = None
        try:
            if command.module.startswith("github_command_center.features.domains"):
                importlib.import_module("github_command_center.local_git_gui")
            factory = command.resolve()
            if command.id == "update":
                window = factory(self, self.repo, __version__)
            else:
                window = factory(self, self.repo)
            if window is not None:
                self._launch_windows[command.id] = window
            self.set_status(f"Opened {command.label}")
        except (*HANDLED_EXCEPTIONS, tk.TclError) as exc:
            messagebox.showerror(
                "Could not open tool",
                f"{command.label} could not be opened.\n\n{exc}",
                parent=self,
            )
        return window

    def _apply_accessibility_prefs(self, *, initial: bool = False) -> None:
        """Apply font_scale/large_text/high_contrast preferences to the shell."""
        try:
            prefs = self._preferences.load()
        except HANDLED_EXCEPTIONS:
            prefs = self.prefs
        try:
            scale = float(prefs.get("font_scale") or 1.0)
        except (TypeError, ValueError):
            scale = 1.0
        if prefs.get("large_text"):
            scale = max(scale, 1.25)
        set_font_scale(scale)
        if prefs.get("high_contrast") and self.theme.get_mode() != "high_contrast":
            self.theme.set_mode("high_contrast")
        if not initial:
            self.theme_text.set(self._theme_button_text())
            self._apply_shell_theme()
            self._refresh_active_view()

    # --------------------------------------------------------------- settings
    def cycle_theme(self) -> str:
        """Cycle the built-in themes, persist the choice, and repaint the shell."""
        mode = self.theme.cycle_theme()
        self.prefs = self._preferences.update(theme_mode=mode)
        self.theme_text.set(self._theme_button_text())
        self._apply_shell_theme()
        self._refresh_active_view()
        self.set_status(f"Theme: {self.theme.label} (saved)")
        return mode

    def toggle_theme(self) -> str:
        """Backward-compatible alias for the old light/dark toggle."""
        return self.cycle_theme()

    def show_help(self) -> None:
        messagebox.showinfo(
            "Command Center",
            "Local Git works without any account.\n\n"
            "Home    set up your workspace, portfolio and fleet plans\n"
            "★       save and switch named repository + branch profiles\n"
            "Ctrl+K  search every tool, including Fleet operations\n"
            "F5      refresh\n"
            "Ctrl+1…7 switch views\n"
            "Ctrl+D  favorite a tool in the palette\n"
            "Ctrl+T  cycle Light, Dark, Midnight and High contrast themes\n\n"
            "Start here: choose your repository in the top bar, then follow the Next action on Home.\n"
            "Everything you see is on your machine. Forge features use the forge CLI you configure.",
            parent=self,
        )


def main() -> None:
    CommandCenterApp().mainloop()
