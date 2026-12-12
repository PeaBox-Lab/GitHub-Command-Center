"""Local configuration for forge connections.

This dialog never signs in and never calls a forge. It records non-secret
context such as a self-hosted hostname or Azure project; authentication stays
inside the CLI the user already trusts.
"""

from __future__ import annotations
from github_command_center.ui.styles import ui_font

import tkinter as tk
from tkinter import messagebox, ttk

from ..core.error_boundary import HANDLED_EXCEPTIONS
from ..services.provider_connections_service import CONNECTION_FIELDS
from .views.base import action_button, card, colors

PROVIDERS = (
    ("gitlab", "GitLab"),
    ("github_enterprise", "GitHub Enterprise Server"),
    ("gitea", "Gitea / Forgejo / Codeberg"),
    ("azure_devops", "Azure DevOps"),
    ("bitbucket", "Bitbucket Cloud / Data Center"),
)

LABELS = {
    "hostname": "Hostname",
    "cli": "CLI",
    "host": "Host override",
    "organization": "Organization URL",
    "project": "Project",
    "repository": "Repository (optional)",
    "workspace": "Workspace (Cloud)",
}

HELP = {
    "gitlab": "Use a hostname for a self-managed GitLab instance. Sign in with 'glab auth login'.",
    "github_enterprise": "Enter your GitHub Enterprise Server hostname. Sign in with 'gh auth login --hostname ...'.",
    "gitea": "Choose 'auto' to use whichever CLI is installed. 'gt --host' supports custom instances; tea uses its own named login.",
    "azure_devops": "Set the context 'az repos pr list' should use. Sign in with 'az login' and install the azure-devops extension when prompted.",
    "bitbucket": "Choose 'auto' to use bkt or bb. Cloud uses a workspace; Data Center uses a host and project. Sign in with 'bkt auth login' or your bb CLI's login command.",
}


class ForgeConnectionDialog(tk.Toplevel):
    def __init__(self, app, provider_id: str = ""):
        super().__init__(app)
        self.app = app
        self.theme = app.theme
        self.initial_provider = provider_id if provider_id in dict(PROVIDERS) else PROVIDERS[0][0]
        self.title("Configure forge connections")
        self.transient(app)
        self.geometry("620x560")
        self.minsize(520, 460)
        c = colors(self)
        self.configure(bg=c["page"])
        self._vars: dict[str, tk.StringVar] = {}
        self._build()

    def _build(self) -> None:
        c = colors(self)
        wrapper = tk.Frame(self, bg=c["page"])
        wrapper.pack(fill="both", expand=True, padx=18, pady=18)

        intro = card(
            wrapper,
            "Forge connections are local only",
            "GCC stores host and project names in a local JSON file. Tokens stay in the CLI's credential store, and nothing here contacts a forge.",
        )
        intro.pack(fill="x")

        form = card(wrapper, "Connection")
        form.pack(fill="both", expand=True, pady=(10, 0))
        chooser = tk.Frame(form, bg=c["card"])
        chooser.pack(fill="x", padx=14, pady=(4, 10))
        tk.Label(chooser, text="Forge", bg=c["card"], fg=c["muted"], font=ui_font(9)).pack(side="left")
        initial_label = dict(PROVIDERS)[self.initial_provider]
        self.provider_var = tk.StringVar(value=initial_label)
        combo = ttk.Combobox(
            chooser,
            textvariable=self.provider_var,
            values=[label for _id, label in PROVIDERS],
            state="readonly",
            width=32,
        )
        combo.pack(side="left", padx=(8, 0))
        combo.bind("<<ComboboxSelected>>", lambda _e: self._render_fields())

        self.help_var = tk.StringVar()
        tk.Label(
            form,
            textvariable=self.help_var,
            bg=c["card"],
            fg=c["muted"],
            font=ui_font(9),
            wraplength=540,
            justify="left",
        ).pack(anchor="w", padx=14, pady=(0, 10))

        self.fields = tk.Frame(form, bg=c["card"])
        self.fields.pack(fill="both", expand=True, padx=14)
        self._render_fields()

        actions = tk.Frame(wrapper, bg=c["page"])
        actions.pack(fill="x", pady=(12, 0))
        ttk.Button(actions, text="Cancel", command=self.destroy).pack(side="right", padx=(6, 0))
        action_button(actions, "Save connection", self._save, primary=True).pack(side="right")
        action_button(actions, "Clear", self._clear).pack(side="left")

    def _provider_id(self) -> str:
        label = self.provider_var.get()
        return next((provider_id for provider_id, text in PROVIDERS if text == label), PROVIDERS[0][0])

    def _render_fields(self) -> None:
        provider_id = self._provider_id()
        self.help_var.set(HELP[provider_id])
        for child in self.fields.winfo_children():
            child.destroy()
        self._vars.clear()
        saved = self.app.connections.settings(provider_id)
        c = colors(self)
        for key in CONNECTION_FIELDS[provider_id]:
            row = tk.Frame(self.fields, bg=c["card"])
            row.pack(fill="x", pady=6)
            tk.Label(
                row,
                text=LABELS[key],
                bg=c["card"],
                fg=c["text"],
                font=ui_font(9, semibold=True),
                width=22,
                anchor="w",
            ).pack(side="left")
            var = tk.StringVar(value=saved.get(key, ""))
            self._vars[key] = var
            if key == "cli":
                ttk.Combobox(
                    row,
                    textvariable=var,
                    values=("auto", "gt", "tea"),
                    state="readonly",
                    width=38,
                ).pack(side="left", fill="x", expand=True)
            else:
                tk.Entry(row, textvariable=var, font=ui_font(10)).pack(
                    side="left", fill="x", expand=True
                )

    def _save(self) -> None:
        provider_id = self._provider_id()
        values = {key: var.get() for key, var in self._vars.items()}
        try:
            self.app.connections.update(provider_id, **values)
            self.app.providers.configure_forge(provider_id, **values)
        except HANDLED_EXCEPTIONS as exc:
            messagebox.showerror("Forge connection", str(exc), parent=self)
            return
        self.app.set_status(f"Saved local connection settings for {provider_id}")
        if hasattr(self.app, "show_view"):
            self.app.show_view("forge")
        self.destroy()

    def _clear(self) -> None:
        provider_id = self._provider_id()
        try:
            self.app.connections.clear(provider_id)
            self.app.providers.configure_forge(provider_id, **{key: "" for key in self._vars})
        except HANDLED_EXCEPTIONS as exc:
            messagebox.showerror("Forge connection", str(exc), parent=self)
            return
        self.app.set_status(f"Cleared local connection settings for {provider_id}")
        self._render_fields()


class ForgeConnectionsCenter:
    """Command-palette entry point for connection settings."""

    def __init__(self, app, _repo: object = None) -> None:
        self.dialog = app.open_forge_connections()


__all__ = ["ForgeConnectionDialog", "ForgeConnectionsCenter"]
