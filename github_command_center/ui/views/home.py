"""Home view: the one screen a developer needs at the start of the day."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from ...core.error_boundary import HANDLED_EXCEPTIONS
from ..styles import ui_font
from .base import (
    HEALTH_COLORS,
    BaseView,
    FlowRow,
    action_button,
    card,
    empty_state,
    section,
    status_badge,
    tree,
)


class HomeView(BaseView):
    refreshes_on_discovery = True

    def build(self):
        # Home stacks banner + workspace + portfolio; at minimum window
        # heights that exceeds the viewport, so the content scrolls
        # (same canvas pattern as Forge). ``self.root`` is the inner
        # content frame, keeping every _render() parent unchanged.
        self._outer = tk.Frame(self.parent, bg=self.colors["page"])
        self._outer.pack(fill="both", expand=True)
        page = self.colors["page"]
        self._home_canvas = tk.Canvas(self._outer, bg=page, highlightthickness=0)
        scrollbar = ttk.Scrollbar(self._outer, orient="vertical", command=self._home_canvas.yview)
        self._home_canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self._home_canvas.pack(side="left", fill="both", expand=True)
        self.root = tk.Frame(self._home_canvas, bg=page)
        self._home_window = self._home_canvas.create_window((0, 0), window=self.root, anchor="nw")
        self.root.bind("<Configure>", self._on_content_configure)
        self._home_canvas.bind("<Configure>", self._on_canvas_configure)
        self._home_canvas.bind("<Enter>", self._bind_wheel)
        self._home_canvas.bind("<Leave>", self._unbind_wheel)
        self._render()
        return self

    def _on_content_configure(self, _event=None) -> None:
        bbox = self._home_canvas.bbox("all")
        if bbox:
            self._home_canvas.configure(scrollregion=bbox)

    def _on_canvas_configure(self, event) -> None:
        self._home_canvas.itemconfigure(self._home_window, width=event.width)

    def _bind_wheel(self, _event=None) -> None:
        self._home_canvas.bind_all("<MouseWheel>", self._on_wheel)
        self._home_canvas.bind_all("<Button-4>", self._on_wheel)
        self._home_canvas.bind_all("<Button-5>", self._on_wheel)

    def _unbind_wheel(self, _event=None) -> None:
        self._home_canvas.unbind_all("<MouseWheel>")
        self._home_canvas.unbind_all("<Button-4>")
        self._home_canvas.unbind_all("<Button-5>")

    def _on_wheel(self, event) -> None:
        if event.num == 4:
            units = -1
        elif event.num == 5:
            units = 1
        else:
            units = int(-event.delta / 120) or (-1 if event.delta > 0 else 1)
        self._home_canvas.yview_scroll(units, "units")

    def refresh(self):
        for child in self.root.winfo_children():
            child.destroy()
        if hasattr(self, "_home_canvas"):
            self._home_canvas.configure(bg=self.colors["page"])
            self.root.configure(bg=self.colors["page"])
        self._render()
        if hasattr(self, "_home_canvas"):
            self._home_canvas.yview_moveto(0)

    def _repo(self):
        return self.app.current_repo()

    def _render(self):
        if self.app._needs_onboarding():
            self._setup_banner()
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
            action_button(actions, "Set up workspace…", self.app.open_onboarding, primary=True).pack(side="left", padx=4)
            action_button(actions, "Clone repository…", self.app.clone_repository).pack(side="left", padx=4)
            action_button(actions, "Refresh workspace", lambda: self.app.discover(callback=self.refresh)).pack(side="left", padx=4)
            return

        summary = card(self.root, repo.name, str(repo.path))
        summary.pack(fill="x", pady=(0, 10))
        badges = tk.Frame(summary, bg=self.colors["card"])
        badges.pack(fill="x", padx=14, pady=(0, 14))
        status_badge(badges, repo.health).pack(side="left", padx=(0, 6))
        tk.Label(badges, text=repo.summary, bg=self.colors["card"], fg=self.colors["muted"], font=ui_font(9)).pack(side="left")

        self._next_action(summary)
        self._quick_actions()
        self._portfolio()

    def _setup_banner(self) -> None:
        box = tk.Frame(
            self.root,
            bg=self.colors["soft"],
            highlightbackground=self.colors["border"],
            highlightthickness=1,
        )
        box.pack(fill="x", pady=(0, 10))
        tk.Label(
            box,
            text="New here? Let GCC find your projects first.",
            bg=self.colors["soft"],
            fg=self.colors["soft_text"],
            font=ui_font(11, semibold=True),
        ).pack(anchor="w", padx=14, pady=(10, 2))
        tk.Label(
            box,
            text="Choose a workspace root and review Ready / Needs attention cards. No sign-in required.",
            bg=self.colors["soft"],
            fg=self.colors["soft_message"],
            font=ui_font(9),
            wraplength=760,
            justify="left",
        ).pack(anchor="w", padx=14)
        action_button(box, "Set up workspace", self.app.open_onboarding, primary=True).pack(anchor="w", padx=14, pady=10)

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
        tk.Label(box, text=title, bg=self.colors["soft"], fg=self.colors["soft_text"], font=ui_font(12, semibold=True)).pack(anchor="w", padx=14, pady=(12, 2))
        tk.Label(box, text=message, bg=self.colors["soft"], fg=self.colors["soft_message"], font=ui_font(10), wraplength=700, justify="left").pack(anchor="w", padx=14)
        action_button(box, f"Open {view.title()}", lambda: self.app.show_view(view), primary=True).pack(anchor="w", padx=14, pady=12)
        self.app.set_hint(command_id)

    def _quick_actions(self):
        box = card(self.root, "Quick actions")
        box.pack(fill="x", pady=(0, 10))
        row = FlowRow(box)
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
            row.add(action_button(row, label, command, primary=index == 0))

    # -------------------------------------------------------------- portfolio
    def _portfolio(self) -> None:
        snapshot = self.app.portfolio.snapshot
        work = card(
            self.root,
            "Workspace portfolio",
            "Local Git state is always ready. Forge status loads only when you ask for it.",
        )
        work.pack(fill="both", expand=True)
        columns = ("name", "health", "details", "forge", "location")
        widget = tree(
            work,
            columns,
            {
                "name": "Repository",
                "health": "Status",
                "details": "Local state",
                "forge": "Forge",
                "location": "Location",
            },
            {"name": 160, "health": 145, "details": 210, "forge": 150, "location": 290},
        )
        for health, color in HEALTH_COLORS.items():
            widget.tag_configure(health, foreground=color)
        for path, name, health, details, forge in self._portfolio_rows():
            widget.insert(
                "",
                "end",
                iid=path,
                values=(name, health, details, forge, path),
                tags=(health,),
            )
        widget.pack(fill="both", expand=True, padx=14, pady=(4, 12))
        widget.bind("<Double-1>", lambda _e: self._open_selected(widget))
        widget.bind("<Return>", lambda _e: self._open_selected(widget))
        widget.bind("<space>", lambda _e: self._open_selected(widget))
        self._portfolio_tree = widget

        controls = FlowRow(work)
        controls.pack(fill="x", padx=14, pady=(0, 4))
        controls.add(action_button(controls, "Refresh local status", lambda: self.app.discover(callback=self.refresh)))
        controls.add(action_button(controls, "Load forge status", self._load_forge))
        self._tools_toggle = controls.add(
            action_button(controls, "Workspace tools ▸", self._toggle_workspace_tools)
        )
        self._tools_row = FlowRow(work)
        # Collapsed by default: agent/fleet launchers stay one click away
        # without crowding the primary portfolio actions.
        for label, command in (
            ("Agent readiness…", lambda: self.app.launch("agent-readiness")),
            ("Agent attribution…", lambda: self.app.launch("agent-attribution")),
            ("Agent prompts…", lambda: self.app.launch("agent-prompts")),
            ("Agent sessions…", lambda: self.app.launch("agent-sessions")),
            ("MCP activity…", lambda: self.app.launch("mcp-audit")),
            ("Task workspace…", lambda: self.app.launch("task-workspaces")),
            ("Workspace groups…", lambda: self.app.launch("workspace-groups")),
            ("Fleet operations…", lambda: self.app.launch("fleet")),
        ):
            self._tools_row.add(action_button(self._tools_row, label, command))
        summary = snapshot.summary
        if summary:
            label = (
                f"{summary.get('ready', 0)} ready · "
                f"{summary.get('needs_attention', 0)} need attention · "
                f"{sum(1 for value in (summary.get('dirty', 0), summary.get('ahead', 0), summary.get('behind', 0)) if value)} active"
            )
            self._portfolio_summary = tk.Label(
                work,
                text=label,
                bg=self.colors["card"],
                fg=self.colors["muted"],
                font=ui_font(9),
            )
            self._portfolio_summary.pack(anchor="w", padx=14, pady=(0, 12))

    def _toggle_workspace_tools(self) -> None:
        row = getattr(self, "_tools_row", None)
        toggle = getattr(self, "_tools_toggle", None)
        if row is None:
            return
        try:
            packed = bool(row.pack_info())
        except tk.TclError:
            packed = False
        if packed:
            row.pack_forget()
            if toggle is not None:
                toggle.config(text="Workspace tools ▸")
        else:
            options = {"fill": "x", "padx": 14, "pady": (0, 8)}
            summary = getattr(self, "_portfolio_summary", None)
            if summary is not None and summary.winfo_exists():
                options["before"] = summary
            row.pack(**options)
            if toggle is not None:
                toggle.config(text="Workspace tools ▾")

    def _portfolio_rows(self) -> list[tuple[str, str, str, str, str]]:
        snapshot = self.app.portfolio.snapshot
        if snapshot.items:
            return [
                (
                    item.path,
                    item.name,
                    item.local.health,
                    self._local_details(item.local),
                    self._forge_label(item.forge),
                )
                for item in snapshot.items
            ]
        return [
            (
                str(item.path),
                item.name,
                item.health,
                item.summary,
                "not loaded",
            )
            for item in self.app.repositories
        ]

    @staticmethod
    def _local_details(local) -> str:
        if not local.valid:
            return local.error or "Unavailable"
        parts = [local.branch or "detached"]
        if local.changed:
            parts.append(f"{local.changed} change{'s' if local.changed != 1 else ''}")
        if local.ahead is not None or local.behind is not None:
            parts.append(f"+{local.ahead or 0}/-{local.behind or 0}")
        return "  ·  ".join(parts)

    @staticmethod
    def _forge_label(forge) -> str:
        if forge.status == "error":
            return "Forge error — retry"
        if forge.status != "ok":
            return "not loaded"
        parts: list[str] = []
        if forge.pull_requests:
            parts.append(f"PR {len(forge.pull_requests)}")
        if forge.review_requested is not None:
            parts.append(f"review {forge.review_requested}")
        if forge.ci_status != "unknown":
            parts.append(f"CI {forge.ci_status}")
        return "  ·  ".join(parts) or "No open items"

    def _load_forge(self) -> None:
        tree_widget = getattr(self, "_portfolio_tree", None)
        selection = tree_widget.selection() if tree_widget else ()
        path = selection[0] if selection else (self.app.repo or "")
        if not path:
            self.app.set_status("Choose a repository before loading forge status.")
            return
        provider = next(
            (
                item
                for item in self.app.providers.available_forges()
                if "pull_requests" in item.info.capabilities
            ),
            None,
        )
        if provider is None:
            self.app.set_status("Install gh or glab to load forge status.")
            return
        self.app.set_status(f"Loading {provider.info.name} status…")
        self.app.run_provider_call(
            provider,
            "pull_requests",
            lambda rows, error: self._forge_pull_requests(
                provider, path, rows, error
            ),
            25,
        )

    def _forge_pull_requests(self, provider, path: str, rows, error: str | None) -> None:
        if error:
            self._attach_forge(path, provider, error=error)
            return
        workflows = getattr(provider, "workflows", None)
        if not callable(workflows):
            self._attach_forge(path, provider, pull_requests=rows)
            return
        self.app.run_provider_call(
            provider,
            "workflows",
            lambda ci_rows, ci_error: self._attach_forge(
                path,
                provider,
                pull_requests=rows,
                workflows=ci_rows,
                error=ci_error or "",
            ),
            10,
        )

    def _attach_forge(self, path: str, provider, **values) -> None:
        try:
            self.app.portfolio.attach_forge(path, provider=provider.info.id, **values)
        except HANDLED_EXCEPTIONS as exc:
            self.app.set_status(f"Forge status failed: {exc}")
            return
        error = values.get("error")
        if error:
            self.app.set_status(f"Forge status failed: {error}")
        else:
            self.app.set_status(f"Loaded {provider.info.name} status")
        self.refresh()

    def _open_selected(self, widget):
        selection = widget.selection()
        if selection:
            self.app.open_repository(selection[0], refresh_view=True)


def build(app, parent):
    return HomeView(app, parent).build()
