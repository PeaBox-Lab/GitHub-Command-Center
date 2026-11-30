"""Forge view: collaboration state through interchangeable providers."""

from __future__ import annotations

import tkinter as tk
import webbrowser

from .base import BaseView, action_button, card, empty_state, tree


class ForgeView(BaseView):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._alert_report = None
        self._alert_error = ""
        self._review_widgets: dict[str, list] = {
            "pull_requests": [],
            "issues": [],
            "my_work": [],
        }

    def build(self):
        self.root = tk.Frame(self.parent, bg=self.colors["page"])
        self.root.pack(fill="both", expand=True)
        self._render()
        return self

    def refresh(self):
        for child in self.root.winfo_children():
            child.destroy()
        self._review_widgets = {"pull_requests": [], "issues": [], "my_work": []}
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

        self._render_alerts()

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

    def _render_alerts(self) -> None:
        box = card(
            self.root,
            "Aggregated forge alerts",
            "Dependency and code-scanning alerts load only when you ask. Each forge is reported separately, so one CLI error cannot hide the others.",
        )
        box.pack(fill="x", pady=(0, 10))
        controls = tk.Frame(box, bg=self.colors["card"])
        controls.pack(fill="x", padx=14, pady=(0, 6))
        status = "No network call has been made."
        if self._alert_error:
            status = self._alert_error
        elif self._alert_report is not None:
            status = self._alert_report.summary
        self._alert_status = tk.StringVar(value=status)
        tk.Label(
            controls,
            textvariable=self._alert_status,
            bg=self.colors["card"],
            fg=self.colors["muted"],
            font=("Segoe UI", 9),
        ).pack(side="left")
        widget = tree(
            box,
            ("provider", "severity", "title", "state", "package"),
            {
                "provider": "Forge",
                "severity": "Severity",
                "title": "Alert",
                "state": "State",
                "package": "Package",
            },
            {"provider": 120, "severity": 100, "title": 350, "state": 100, "package": 160},
        )
        load_button = action_button(controls, "Load alerts", self._load_alerts)
        load_button.pack(side="right")
        self._alerts_button = load_button
        self._alerts_tree = widget
        self._fill_alerts()

    def _load_alerts(self) -> None:
        button = getattr(self, "_alerts_button", None)
        if button is not None and button.winfo_exists():
            button.config(state="disabled", text="Loading…")
        self.app.set_status("Loading forge alerts…")
        self.app.run_forge_alerts(self._accept_alerts)

    def _accept_alerts(self, report, error: str | None) -> None:
        self._alert_report = report
        self._alert_error = error or ""
        self._fill_alerts()
        if not error and report is not None:
            self.app.set_status(report.summary)

    def _fill_alerts(self) -> None:
        widget = getattr(self, "_alerts_tree", None)
        if widget is None or not widget.winfo_exists():
            return
        for item in widget.get_children():
            widget.delete(item)
        button = getattr(self, "_alerts_button", None)
        if self._alert_error:
            widget.insert(
                "", "end", values=("", "", f"Could not load alerts: {self._alert_error}", "", "")
            )
            self._alert_status.set(self._alert_error)
            if button is not None and button.winfo_exists():
                button.config(state="normal", text="Retry")
            return
        report = self._alert_report
        if report is None:
            widget.insert(
                "",
                "end",
                values=("", "", "Click Load alerts to fetch from available forges", "", ""),
            )
            return
        for alert in report.alerts:
            widget.insert(
                "",
                "end",
                values=(
                    alert.provider_name,
                    alert.severity,
                    alert.title,
                    alert.state,
                    alert.package,
                ),
            )
        for issue in report.issues:
            widget.insert(
                "",
                "end",
                values=(issue.provider_name, "issue", f"{issue.reason} ({issue.provider})", "", ""),
            )
        if not report.alerts and not report.issues:
            widget.insert("", "end", values=("", "", "No alerts or provider issues", "", ""))
        self._alert_status.set(report.summary)
        if button is not None and button.winfo_exists():
            button.config(state="normal", text="Load alerts")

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

        if "my_work" in provider.info.capabilities:
            self._render_review_queue(
                box,
                provider,
                kind="my_work",
                title="My work",
                load_label="Load my work",
                method="my_work",
                empty_message="Click Load my work to fetch assigned and review-requested items",
                columns=("kind", "category", "number", "title", "state", "author"),
                headings={
                    "kind": "Type", "category": "Bucket", "number": "#",
                    "title": "Title", "state": "State", "author": "Author",
                },
                widths={"kind": 110, "category": 120, "number": 60, "title": 360,
                        "state": 90, "author": 140},
            )
        if "pull_requests" in provider.info.capabilities:
            self._render_review_queue(
                box,
                provider,
                kind="pull_requests",
                title="Pull requests",
                load_label="Load pull requests",
                method="pull_requests",
                empty_message="Click Load pull requests to fetch open pull requests",
            )
        if "issues" in provider.info.capabilities:
            self._render_review_queue(
                box,
                provider,
                kind="issues",
                title="Issues",
                load_label="Load issues",
                method="issues",
                empty_message="Click Load issues to fetch open issues",
            )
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

    def _render_review_queue(
        self,
        box,
        provider,
        *,
        kind: str,
        title: str,
        load_label: str,
        method: str,
        empty_message: str,
        columns: tuple[str, ...] = ("number", "title", "state", "author"),
        headings: dict[str, str] | None = None,
        widths: dict[str, int] | None = None,
    ) -> None:
        """Render one user-initiated, background-loaded review queue."""
        tk.Label(
            box,
            text=title,
            bg=self.colors["card"],
            fg=self.colors["text"],
            font=("Segoe UI Semibold", 10),
        ).pack(anchor="w", padx=14, pady=(4, 0))
        controls = tk.Frame(box, bg=self.colors["card"])
        controls.pack(fill="x", padx=14, pady=(4, 0))
        widget = tree(
            box,
            columns,
            headings or {"number": "#", "title": "Title", "state": "State", "author": "Author"},
            widths or {"number": 70, "title": 470, "state": 100, "author": 160},
        )
        widget._gccc_urls: dict[str, str] = {}
        load_button = action_button(
            controls,
            load_label,
            lambda: self._load_review_rows(
                provider, method, widget, load_button, load_label, empty_message, columns
            ),
        )
        load_button.pack(side="right")
        open_button = action_button(
            controls, "Open selected", lambda: self._open_selected_url(widget)
        )
        open_button.pack(side="right", padx=6)
        widget._gccc_load_button = load_button
        widget._gccc_open_button = open_button
        widget.insert("", "end", values=("", empty_message, "", ""))
        widget.bind("<Double-1>", lambda _event: self._open_selected_url(widget))
        widget.pack(fill="both", expand=True, padx=14, pady=(4, 8))
        self._review_widgets.setdefault(kind, []).append(widget)

    def _load_review_rows(
        self,
        provider,
        method: str,
        widget,
        button,
        load_label: str,
        empty_message: str,
        columns: tuple[str, ...],
    ) -> None:
        """Fetch in the background so navigation never blocks on the network."""
        if not widget.winfo_exists():
            return
        button.config(state="disabled", text="Loading…")
        topic = load_label.removeprefix("Load ").lower()
        self.app.set_status(f"Loading {topic} from {provider.info.name}…")
        self.app.run_provider_call(
            provider,
            method,
            lambda rows, error=None: self._fill_review_rows(
                widget, button, load_label, empty_message, columns, rows, error
            ),
            25,
        )

    def _fill_review_rows(
        self,
        widget,
        button,
        load_label: str,
        empty_message: str,
        columns: tuple[str, ...],
        rows,
        error: str | None = None,
    ) -> None:
        if not widget.winfo_exists():
            return
        for item in widget.get_children():
            widget.delete(item)
        urls = getattr(widget, "_gccc_urls", {})
        urls.clear()
        topic = load_label.removeprefix("Load ").lower()
        if error:
            widget.insert("", "end", values=("", f"Could not load {topic}: {error}", "", ""))
            if button.winfo_exists():
                button.config(state="normal", text="Retry")
            return
        for row in rows:
            item = widget.insert(
                "",
                "end",
                values=self._row_values(row, columns),
            )
            urls[item] = str(row.get("url") or "")
        if not rows:
            widget.insert("", "end", values=("", empty_message, "", ""))
        if button.winfo_exists():
            button.config(state="normal", text=load_label)
        self.app.set_status(f"Loaded {len(rows)} {topic}")

    @staticmethod
    def _row_values(row: dict, columns: tuple[str, ...]) -> tuple:
        values = []
        for column in columns:
            if column == "author":
                author = row.get("author") or {}
                values.append(
                    author.get("login", "") if isinstance(author, dict) else str(author)
                )
            else:
                values.append(row.get(column, ""))
        return tuple(values)

    def _open_selected_url(self, widget) -> None:
        """Open a user-selected review row in the browser, never during render."""
        if not widget.winfo_exists():
            return
        selection = widget.selection()
        if not selection:
            self.app.set_status("Select a row first")
            return
        url = getattr(widget, "_gccc_urls", {}).get(selection[0], "")
        if not url.startswith(("https://", "http://")):
            self.app.set_status("Selected item has no safe web link")
            return
        webbrowser.open(url)
        self.app.set_status(f"Opened selected item in browser: {url}")

    def _show_errors(self) -> None:
        from tkinter import messagebox

        messagebox.showwarning(
            "Provider errors",
            "\n".join(self.app.providers.errors) or "No provider errors.",
            parent=self.root,
        )


def build(app, parent):
    return ForgeView(app, parent).build()
