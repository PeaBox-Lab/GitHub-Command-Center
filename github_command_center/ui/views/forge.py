"""Forge view: collaboration state through interchangeable providers."""

from __future__ import annotations

import tkinter as tk
import webbrowser

from .base import BaseView, action_button, card, empty_state, tree


class ForgeView(BaseView):
    def build(self):
        self.root = tk.Frame(self.parent, bg=self.colors["page"])
        self.root.pack(fill="both", expand=True)
        self._render()
        return self

    def refresh(self):
        for child in self.root.winfo_children():
            child.destroy()
        self._render()

    def _render(self):
        available = self.app.providers.available_forges()
        section = card(
            self.root,
            "Available forge CLIs",
            "Local Git needs no account. Adapters are detected from installed CLI tools; sign in with the CLI to use collaboration features.",
        )
        section.pack(fill="x", pady=(0, 10))
        row = tk.Frame(section, bg=self.colors["card"])
        row.pack(fill="x", padx=14, pady=(0, 14))
        tk.Label(
            row,
            text=f"{len(available)} of {len(self.app.providers.forges())} available",
            bg=self.colors["card"],
            fg=self.colors["success"] if available else self.colors["warning"],
            font=("Segoe UI Semibold", 10),
        ).pack(side="left")
        action_button(row, "Configure connections", self.app.open_forge_connections).pack(side="right", padx=6)
        action_button(row, "Refresh", self.refresh).pack(side="right")
        if self.app.providers.errors:
            action_button(row, "Provider errors", self._show_errors).pack(side="right", padx=6)

        if not available:
            empty_state(
                self.root,
                "No forge connected yet",
                "All Git, recovery and workspace tools work offline. Install gh, glab, gt/tea or az and sign in with that CLI to enable pull requests here.",
                action="Refresh status",
                command=self.refresh,
            ).pack(fill="both", expand=True)
            return

        for provider in available:
            self._render_provider(provider)

    def _render_provider(self, provider) -> None:
        box = card(self.root, provider.info.name, provider.info.description)
        box.pack(fill="both", expand=True, pady=(0, 10))
        header = tk.Frame(box, bg=self.colors["card"])
        header.pack(fill="x", padx=14, pady=(0, 8))
        for capability in provider.info.capabilities:
            tk.Label(
                header,
                text=capability.replace("_", " ").title(),
                bg=self.colors["soft"],
                fg=self.colors["soft_text"],
                font=("Segoe UI", 8),
                padx=7,
                pady=2,
            ).pack(side="left", padx=(0, 5))
        if callable(getattr(provider, "configure", None)):
            action_button(
                header,
                "Configure",
                lambda provider_id=provider.info.id: self._configure(provider_id),
            ).pack(side="right", padx=(0, 6))
        action_button(
            header,
            "Open in browser",
            lambda url=provider.info.homepage: webbrowser.open(url),
        ).pack(side="right")

        if "pull_requests" in provider.info.capabilities:
            controls = tk.Frame(box, bg=self.colors["card"])
            controls.pack(fill="x", padx=14, pady=(4, 0))
            widget = tree(
                box,
                ("number", "title", "state", "author"),
                {"number": "#", "title": "Title", "state": "State", "author": "Author"},
                {"number": 70, "title": 470, "state": 100, "author": 160},
            )
            load_button = action_button(
                controls,
                "Load pull requests",
                lambda: self._load_pull_requests(provider, widget, load_button),
            )
            load_button.pack(side="right")
            widget.insert("", "end", values=("", "Click Load to fetch open pull requests", "", ""))
            widget.pack(fill="both", expand=True, padx=14, pady=(4, 8))
        bar = tk.Frame(box, bg=self.colors["card"])
        bar.pack(fill="x", padx=14, pady=(0, 14))
        for label, capability, command_id in (
            ("Pull requests", "pull_requests", "pull-requests"),
            ("Actions", "actions", "actions"),
            ("Security", "security", "security"),
        ):
            if capability in provider.info.capabilities:
                action_button(bar, label, lambda cid=command_id: self.app.launch(cid)).pack(side="left", padx=3)

    def _configure(self, provider_id: str) -> None:
        self.app.open_forge_connections(provider_id)

    def _load_pull_requests(self, provider, widget, button) -> None:
        """Fetch in the background so navigation never blocks on the network."""
        if not widget.winfo_exists():
            return
        button.config(state="disabled", text="Loading…")
        self.app.set_status(f"Loading pull requests from {provider.info.name}…")
        self.app.run_provider_call(
            provider,
            "pull_requests",
            lambda rows, error=None: self._fill_pull_requests(widget, button, rows, error),
            25,
        )

    def _fill_pull_requests(self, widget, button, rows, error: str | None = None) -> None:
        if not widget.winfo_exists():
            return
        for item in widget.get_children():
            widget.delete(item)
        if error:
            widget.insert("", "end", values=("", f"Could not load pull requests: {error}", "", ""))
            if button.winfo_exists():
                button.config(state="normal", text="Retry")
            return
        for pr in rows:
            author = pr.get("author") or {}
            widget.insert(
                "",
                "end",
                values=(
                    pr.get("number", ""),
                    pr.get("title", ""),
                    pr.get("state", ""),
                    author.get("login", "") if isinstance(author, dict) else str(author),
                ),
            )
        if not rows:
            widget.insert("", "end", values=("", "No open pull requests found", "", ""))
        if button.winfo_exists():
            button.config(state="normal", text="Load pull requests")
        self.app.set_status(f"Loaded {len(rows)} pull requests")

    def _show_errors(self) -> None:
        from tkinter import messagebox

        messagebox.showwarning(
            "Provider errors",
            "\n".join(self.app.providers.errors) or "No provider errors.",
            parent=self.root,
        )


def build(app, parent):
    return ForgeView(app, parent).build()
