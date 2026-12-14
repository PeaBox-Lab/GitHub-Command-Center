"""Forge view: collaboration state through interchangeable providers."""

from __future__ import annotations

import tkinter as tk
import webbrowser
from tkinter import ttk
from typing import Callable

from ..styles import ui_font
from .base import BaseView, action_button, card, empty_state, tree

_DETAIL_COLUMNS = ("kind", "number", "title", "state", "author")
_SEARCH_SCOPE_KEYS = {
    "Issues": "issues",
    "Pull requests": "prs",
    "Repositories": "repos",
}
_SEARCH_COLUMNS = ("kind", "number", "title", "state", "repository", "author")


class ForgeView(BaseView):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._alert_report = None
        self._alert_error = ""
        self._collapsed_queues: dict[str, bool] = {}
        self._forge_inputs: dict[str, str] = {}
        self._queue_snapshots: dict[str, list] = {}
        self._review_widgets: dict[str, list] = {
            "pull_requests": [],
            "issues": [],
            "my_work": [],
            "search": [],
            "repository": [],
            "repo_list": [],
            "pull_request_detail": [],
            "pull_request_files": [],
            "issue_detail": [],
            "run_detail": [],
            "release_detail": [],
            "actions": [],
            "releases": [],
            "workflow_list": [],
            "cache_list": [],
        }

    def build(self):
        self.root = tk.Frame(self.parent, bg=self.colors["page"])
        self.root.pack(fill="both", expand=True)
        page = self.colors["page"]
        # The Forge view stacks many panels; a plain packed frame clips the
        # lower ones at small heights. A canvas keeps every panel reachable.
        self._forge_canvas = tk.Canvas(self.root, bg=page, highlightthickness=0)
        self._forge_scrollbar = ttk.Scrollbar(
            self.root, orient="vertical", command=self._forge_canvas.yview
        )
        self._forge_canvas.configure(yscrollcommand=self._forge_scrollbar.set)
        self._forge_scrollbar.pack(side="right", fill="y")
        self._forge_canvas.pack(side="left", fill="both", expand=True)
        self._content = tk.Frame(self._forge_canvas, bg=page)
        self._forge_window = self._forge_canvas.create_window(
            (0, 0), window=self._content, anchor="nw"
        )
        self._content.bind("<Configure>", self._on_content_configure)
        self._forge_canvas.bind("<Configure>", self._on_canvas_configure)
        self._forge_canvas.bind("<Enter>", self._bind_wheel)
        self._forge_canvas.bind("<Leave>", self._unbind_wheel)
        self._render()
        return self

    def _capture_forge_inputs(self) -> None:
        """Remember typed search/detail values so refresh keeps them."""
        for kind in ("pull_request_detail", "pr_files", "issue_detail", "run_detail", "release_detail"):
            for widget in self._review_widgets.get(kind, []):
                entry = getattr(widget, "_gccc_number", None)
                if entry is not None and entry.winfo_exists():
                    self._forge_inputs[kind] = entry.get()
        for widget in self._review_widgets.get("search", []):
            query = getattr(widget, "_gccc_query", None)
            scope = getattr(widget, "_gccc_scope", None)
            if query is not None and query.winfo_exists():
                self._forge_inputs["search_query"] = query.get()
            if scope is not None and scope.winfo_exists():
                self._forge_inputs["search_scope"] = scope.get()

    def _kind_for_widget(self, widget) -> str | None:
        for kind, widgets in self._review_widgets.items():
            if widget in widgets:
                return kind
        return None

    def _store_snapshot(self, widget) -> None:
        kind = self._kind_for_widget(widget)
        if kind is None:
            return
        urls = getattr(widget, "_gccc_urls", {})
        self._queue_snapshots[kind] = [
            (widget.item(item, "values"), str(urls.get(item, "")))
            for item in widget.get_children()
        ]

    def _restore_snapshot(self, widget, kind: str) -> None:
        snapshot = self._queue_snapshots.get(kind)
        if not snapshot:
            return
        for item in widget.get_children():
            widget.delete(item)
        urls = getattr(widget, "_gccc_urls", {})
        for values, url in snapshot:
            iid = widget.insert("", "end", values=values)
            urls[iid] = url

    def _on_content_configure(self, _event=None) -> None:
        bbox = self._forge_canvas.bbox("all")
        if bbox:
            self._forge_canvas.configure(scrollregion=bbox)

    def _on_canvas_configure(self, event) -> None:
        self._forge_canvas.itemconfigure(self._forge_window, width=event.width)

    def _bind_wheel(self, _event=None) -> None:
        self._forge_canvas.bind_all("<MouseWheel>", self._on_wheel)
        self._forge_canvas.bind_all("<Button-4>", self._on_wheel)
        self._forge_canvas.bind_all("<Button-5>", self._on_wheel)

    def _unbind_wheel(self, _event=None) -> None:
        self._forge_canvas.unbind_all("<MouseWheel>")
        self._forge_canvas.unbind_all("<Button-4>")
        self._forge_canvas.unbind_all("<Button-5>")

    def _on_wheel(self, event) -> None:
        if event.num == 4:
            units = -1
        elif event.num == 5:
            units = 1
        else:
            units = int(-event.delta / 120) or (-1 if event.delta > 0 else 1)
        self._forge_canvas.yview_scroll(units, "units")

    def refresh(self):
        self._capture_forge_inputs()
        content = getattr(self, "_content", self.root)
        for child in content.winfo_children():
            child.destroy()
        if hasattr(self, "_forge_canvas"):
            self._forge_canvas.configure(bg=self.colors["page"])
            self._content.configure(bg=self.colors["page"])
        self._review_widgets = {
            "pull_requests": [], "issues": [], "my_work": [], "search": [],
            "repository": [], "repo_list": [], "pull_request_detail": [],
            "pull_request_files": [], "issue_detail": [],
            "run_detail": [], "release_detail": [], "actions": [], "releases": [],
            "workflow_list": [], "cache_list": [],
        }
        self._render()
        if hasattr(self, "_forge_canvas"):
            self._forge_canvas.yview_moveto(0)

    def _render(self):
        available = self.app.providers.available_forges()
        section = card(
            self._content,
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
            font=ui_font(10, semibold=True),
        ).pack(side="left")
        action_button(row, "Configure connections", self.app.open_forge_connections).pack(side="right", padx=6)
        action_button(row, "Refresh", self.refresh).pack(side="right")
        if self.app.providers.errors:
            action_button(row, "Provider errors", self._show_errors).pack(side="right", padx=6)

        self._render_alerts()

        if not available:
            empty_state(
                self._content,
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
            self._content,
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
            font=ui_font(9),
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
        box = card(self._content, provider.info.name, provider.info.description)
        box.pack(fill="both", expand=True, pady=(0, 10))
        header = tk.Frame(box, bg=self.colors["card"])
        header.pack(fill="x", padx=14, pady=(0, 8))
        capabilities = list(provider.info.capabilities)
        visible = capabilities[:10]
        for capability in visible:
            tk.Label(
                header,
                text=capability.replace("_", " ").title(),
                bg=self.colors["soft"],
                fg=self.colors["soft_text"],
                font=ui_font(8),
                padx=7,
                pady=2,
            ).pack(side="left", padx=(0, 5))
        if len(capabilities) > len(visible):
            tk.Label(
                header,
                text=f"+{len(capabilities) - len(visible)} more",
                bg=self.colors["soft"],
                fg=self.colors["soft_text"],
                font=ui_font(8),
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

        if "repository" in provider.info.capabilities:
            self._render_review_queue(
                box,
                provider,
                kind="repository",
                title="Repository",
                load_label="Load repository",
                method="repository",
                empty_message="Click Load repository to read current repository details",
                columns=("number", "title", "state", "author"),
                headings={
                    "number": "Repository", "title": "Description",
                    "state": "Visibility", "author": "Default branch",
                },
                widths={"number": 200, "title": 380, "state": 110, "author": 130},
                arguments=lambda: (),
            )
        if "repo_list" in provider.info.capabilities:
            self._render_review_queue(
                box,
                provider,
                kind="repo_list",
                title="My repositories",
                load_label="Load repositories",
                method="repo_list",
                empty_message="Click Load repositories to list your repositories",
                headings={
                    "number": "Repository", "title": "Description",
                    "state": "Visibility", "author": "Language",
                },
                widths={"number": 220, "title": 360, "state": 110, "author": 130},
            )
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
        if "search" in provider.info.capabilities:
            self._render_search(box, provider)
        if "pr_detail" in provider.info.capabilities:
            self._render_detail(
                box, provider,
                kind="pull_request_detail",
                title="Pull request detail",
                method="pr_detail",
                placeholder="Enter a PR number, then press Load details",
            )
        if "pr_files" in provider.info.capabilities:
            self._render_detail(
                box, provider,
                kind="pr_files",
                title="Pull request files",
                method="pr_files",
                placeholder="Enter a PR number, then press Load files",
            )
        if "issue_detail" in provider.info.capabilities:
            self._render_detail(
                box, provider,
                kind="issue_detail",
                title="Issue detail",
                method="issue_detail",
                placeholder="Enter an issue number, then press Load details",
            )
        if "run_detail" in provider.info.capabilities:
            self._render_detail(
                box, provider,
                kind="run_detail",
                title="Actions run detail",
                method="run_detail",
                placeholder="Enter a run ID, then press Load details",
            )
        if "release_detail" in provider.info.capabilities:
            self._render_detail(
                box, provider,
                kind="release_detail",
                title="Release detail",
                method="release_detail",
                placeholder="Enter a release tag, then press Load details",
                numeric=False,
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
        if "actions" in provider.info.capabilities:
            self._render_review_queue(
                box,
                provider,
                kind="actions",
                title="Actions runs",
                load_label="Load actions",
                method="actions",
                empty_message="Click Load actions to fetch recent workflow runs",
            )
        if "releases" in provider.info.capabilities:
            self._render_review_queue(
                box,
                provider,
                kind="releases",
                title="Releases",
                load_label="Load releases",
                method="releases",
                empty_message="Click Load releases to fetch published releases",
                open_selected=False,
            )
        if "workflow_list" in provider.info.capabilities:
            self._render_review_queue(
                box,
                provider,
                kind="workflow_list",
                title="Workflow definitions",
                load_label="Load workflows",
                method="workflow_list",
                empty_message="Click Load workflows to list workflow definitions",
                headings={
                    "number": "ID", "title": "Workflow",
                    "state": "State", "author": "Path",
                },
                widths={"number": 90, "title": 300, "state": 110, "author": 330},
                open_selected=False,
            )
        if "cache_list" in provider.info.capabilities:
            self._render_review_queue(
                box,
                provider,
                kind="cache_list",
                title="Actions caches",
                load_label="Load caches",
                method="cache_list",
                empty_message="Click Load caches to list Actions caches",
                headings={
                    "number": "ID", "title": "Key",
                    "state": "Ref", "author": "Size",
                },
                widths={"number": 80, "title": 380, "state": 260, "author": 90},
                open_selected=False,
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

    def _render_search(self, box, provider) -> None:
        """Render a query box whose results load only on an explicit search."""
        tk.Label(
            box,
            text="Search",
            bg=self.colors["card"],
            fg=self.colors["text"],
            font=ui_font(10, semibold=True),
        ).pack(anchor="w", padx=14, pady=(4, 0))
        controls = tk.Frame(box, bg=self.colors["card"])
        controls.pack(fill="x", padx=14, pady=(4, 0))

        query_entry = tk.Entry(controls, width=38)
        query_entry.pack(side="left", padx=(0, 6))
        query_entry.insert(0, self._forge_inputs.get("search_query", ""))
        stored_scope = self._forge_inputs.get("search_scope", "Issues")
        scope_var = tk.StringVar(value=stored_scope if stored_scope in _SEARCH_SCOPE_KEYS else "Issues")
        scope = ttk.Combobox(
            controls,
            textvariable=scope_var,
            values=tuple(_SEARCH_SCOPE_KEYS),
            state="readonly",
            width=16,
        )
        scope.pack(side="left", padx=(0, 6))

        widget = tree(
            box,
            _SEARCH_COLUMNS,
            {
                "kind": "Type", "number": "#", "title": "Title", "state": "State",
                "repository": "Repository", "author": "Author",
            },
            {
                "kind": 110, "number": 60, "title": 330, "state": 90,
                "repository": 180, "author": 130,
            },
        )
        widget._gccc_urls: dict[str, str] = {}
        widget._gccc_query = query_entry
        widget._gccc_scope = scope
        search_button = action_button(
            controls, "Search", lambda: self._run_search(provider, widget)
        )
        search_button.pack(side="right")
        open_button = action_button(
            controls, "Open selected", lambda: self._open_selected_url(widget)
        )
        open_button.pack(side="right", padx=6)
        widget._gccc_button = search_button
        widget._gccc_open_button = open_button
        widget.insert(
            "", "end",
            values=("", "", "Enter a query and press Search to fetch results", "", "", ""),
        )
        self._restore_snapshot(widget, "search")
        query_entry.bind("<Return>", lambda _event: self._run_search(provider, widget))
        widget.bind("<Double-1>", lambda _event: self._open_selected_url(widget))
        widget.bind("<Return>", lambda _event: self._open_selected_url(widget))
        widget.pack(fill="both", expand=True, padx=14, pady=(4, 8))
        self._review_widgets.setdefault("search", []).append(widget)

    def _run_search(self, provider, widget) -> None:
        if not widget.winfo_exists():
            return
        query_entry = getattr(widget, "_gccc_query", None)
        scope_widget = getattr(widget, "_gccc_scope", None)
        button = getattr(widget, "_gccc_button", None)
        query = query_entry.get().strip() if query_entry and query_entry.winfo_exists() else ""
        if not query:
            self.app.set_status("Type a search query first")
            return
        scope_label = (
            scope_widget.get()
            if scope_widget and scope_widget.winfo_exists()
            else "Issues"
        )
        scope = _SEARCH_SCOPE_KEYS.get(scope_label, "issues")
        if button and button.winfo_exists():
            button.config(state="disabled", text="Searching…")
        self.app.set_status(f"Searching {scope_label.lower()} for {query}…")
        self.app.run_provider_call(
            provider,
            "search",
            lambda rows, error=None: self._fill_search_rows(widget, button, rows, error),
            query,
            scope,
            25,
        )

    def _fill_search_rows(self, widget, button, rows, error: str | None = None) -> None:
        if not widget.winfo_exists():
            return
        for item in widget.get_children():
            widget.delete(item)
        urls = getattr(widget, "_gccc_urls", {})
        urls.clear()
        if error:
            self._queue_snapshots.pop("search", None)
            widget.insert(
                "", "end", values=("", "", f"Could not search: {error}", "", "", "")
            )
            if button and button.winfo_exists():
                button.config(state="normal", text="Retry")
            return
        for row in rows:
            item = widget.insert(
                "", "end", values=self._row_values(row, _SEARCH_COLUMNS)
            )
            urls[item] = str(row.get("url") or "")
        if not rows:
            widget.insert(
                "", "end", values=("", "", "No matches found", "", "", "")
            )
        else:
            self._store_snapshot(widget)
        if button and button.winfo_exists():
            button.config(state="normal", text="Search")
        self.app.set_status(f"Found {len(rows)} search result{'s' if len(rows) != 1 else ''}")

    def _render_detail(
        self,
        box,
        provider,
        *,
        kind: str,
        title: str,
        method: str,
        placeholder: str,
        numeric: bool = True,
    ) -> None:
        """Render a by-identifier inspector that loads only on user request."""
        tk.Label(
            box,
            text=title,
            bg=self.colors["card"],
            fg=self.colors["text"],
            font=ui_font(10, semibold=True),
        ).pack(anchor="w", padx=14, pady=(4, 0))
        controls = tk.Frame(box, bg=self.colors["card"])
        controls.pack(fill="x", padx=14, pady=(4, 0))
        number_entry = tk.Entry(controls, width=24 if not numeric else 10)
        number_entry.pack(side="left", padx=(0, 6))
        number_entry.insert(0, self._forge_inputs.get(kind, ""))

        widget = tree(
            box,
            _DETAIL_COLUMNS,
            {
                "kind": "Type", "number": "#", "title": "Title / detail",
                "state": "State", "author": "Author",
            },
            {"kind": 110, "number": 70, "title": 480, "state": 110, "author": 130},
        )
        widget._gccc_urls: dict[str, str] = {}
        widget._gccc_number = number_entry
        button = action_button(
            controls,
            "Load details",
            lambda: self._run_detail(provider, widget, button, method, placeholder, numeric),
        )
        button.pack(side="right")
        open_button = action_button(
            controls, "Open selected", lambda: self._open_selected_url(widget)
        )
        open_button.pack(side="right", padx=6)
        widget._gccc_button = button
        widget._gccc_open_button = open_button
        widget.insert("", "end", values=self._message_row(_DETAIL_COLUMNS, placeholder))
        self._restore_snapshot(widget, kind)
        number_entry.bind(
            "<Return>",
            lambda _event: self._run_detail(provider, widget, button, method, placeholder, numeric),
        )
        widget.bind("<Double-1>", lambda _event: self._open_selected_url(widget))
        widget.bind("<Return>", lambda _event: self._open_selected_url(widget))
        widget.pack(fill="both", expand=True, padx=14, pady=(4, 8))
        self._review_widgets.setdefault(kind, []).append(widget)

    def _run_detail(
        self,
        provider,
        widget,
        button,
        method: str,
        placeholder: str,
        numeric: bool = True,
    ) -> None:
        entry = getattr(widget, "_gccc_number", None)
        raw = entry.get().strip() if entry and entry.winfo_exists() else ""
        if numeric:
            try:
                value = int(raw)
            except (TypeError, ValueError):
                self.app.set_status("Enter a numeric item number")
                return
            if value <= 0:
                self.app.set_status("Enter a positive item number")
                return
        else:
            if (
                not raw
                or len(raw) > 128
                or raw.startswith("-")
                or any(char.isspace() for char in raw)
            ):
                self.app.set_status("Enter a release tag without spaces (at most 128 characters)")
                return
            value = raw
        self._load_review_rows(
            provider,
            method,
            widget,
            button,
            "Load details",
            placeholder,
            _DETAIL_COLUMNS,
            lambda: (value,),
        )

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
        arguments: Callable[[], tuple] | None = None,
        open_selected: bool = True,
    ) -> None:
        """Render one user-initiated, background-loaded review queue."""
        collapsed = self._collapsed_queues.get(kind, False)
        header = tk.Frame(box, bg=self.colors["card"])
        header.pack(fill="x", padx=14, pady=(6, 0))
        body = tk.Frame(box, bg=self.colors["card"])
        body.pack(fill="x")
        toggle = action_button(
            header,
            "▸" if collapsed else "▾",
            lambda: self._toggle_queue(kind, controls, widget, toggle),
        )
        toggle.pack(side="left", padx=(0, 4))
        tk.Label(
            header,
            text=title,
            bg=self.colors["card"],
            fg=self.colors["text"],
            font=ui_font(10, semibold=True),
        ).pack(side="left")
        controls = tk.Frame(body, bg=self.colors["card"])
        if not collapsed:
            controls.pack(fill="x", padx=14, pady=(4, 0))
        widget = tree(
            body,
            columns,
            headings or {"number": "#", "title": "Title", "state": "State", "author": "Author"},
            widths or {"number": 70, "title": 470, "state": 100, "author": 160},
        )
        widget._gccc_urls: dict[str, str] = {}
        argument_source = arguments or (lambda: (25,))
        load_button = action_button(
            controls,
            load_label,
            lambda: self._load_review_rows(
                provider, method, widget, load_button, load_label, empty_message,
                columns, argument_source,
            ),
        )
        load_button.pack(side="right")
        if open_selected:
            open_button = action_button(
                controls, "Open selected", lambda: self._open_selected_url(widget)
            )
            open_button.pack(side="right", padx=6)
            widget._gccc_open_button = open_button
        widget._gccc_load_button = load_button
        widget._gccc_toggle = toggle
        widget.insert("", "end", values=self._message_row(columns, empty_message))
        if open_selected:
            widget.bind("<Double-1>", lambda _event: self._open_selected_url(widget))
        widget.bind("<Return>", lambda _event: self._open_selected_url(widget))
        if not collapsed:
            widget.pack(fill="both", expand=True, padx=14, pady=(4, 8))
        self._restore_snapshot(widget, kind)
        self._review_widgets.setdefault(kind, []).append(widget)

    def _toggle_queue(self, kind: str, controls, widget, toggle) -> None:
        """Collapse/expand one queue section; state survives refresh."""
        collapsed = not self._collapsed_queues.get(kind, False)
        self._collapsed_queues[kind] = collapsed
        if collapsed:
            controls.pack_forget()
            widget.pack_forget()
            toggle.config(text="▸")
        else:
            controls.pack(fill="x", padx=14, pady=(4, 0))
            widget.pack(fill="both", expand=True, padx=14, pady=(4, 8))
            toggle.config(text="▾")

    def _load_review_rows(
        self,
        provider,
        method: str,
        widget,
        button,
        load_label: str,
        empty_message: str,
        columns: tuple[str, ...],
        arguments: Callable[[], tuple],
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
            *arguments(),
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
            kind = self._kind_for_widget(widget)
            if kind:
                self._queue_snapshots.pop(kind, None)
            widget.insert(
                "", "end",
                values=self._message_row(columns, f"Could not load {topic}: {error}"),
            )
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
            widget.insert("", "end", values=self._message_row(columns, empty_message))
        elif self._kind_for_widget(widget):
            self._store_snapshot(widget)
        if button.winfo_exists():
            button.config(state="normal", text=load_label)
        self.app.set_status(f"Loaded {len(rows)} {topic}")

    @staticmethod
    def _message_row(columns: tuple[str, ...], message: str) -> tuple:
        values = [""] * len(columns)
        values[1 if len(values) > 1 else 0] = message
        return tuple(values)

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
