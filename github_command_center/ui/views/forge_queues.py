"""Forge view: provider panels, search, detail inspectors and review queues.

Rendered as a mixin of :class:`forge.ForgeView`; every panel loads only
on an explicit user request through the shared background provider path.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING, Any, Callable

from ..styles import ui_font
from .base import action_button, card, tree

_DETAIL_COLUMNS = ("kind", "number", "title", "state", "author")
_SEARCH_SCOPE_KEYS = {
    "Issues": "issues",
    "Pull requests": "prs",
    "Repositories": "repos",
}
_SEARCH_COLUMNS = ("kind", "number", "title", "state", "repository", "author")


class ForgeQueuesMixin:
    if TYPE_CHECKING:
        # Supplied by ForgeView (facade) when the mixin is composed.
        app: Any
        _content: Any
        _collapsed_queues: dict[str, bool]
        _forge_inputs: dict[str, str]
        _queue_snapshots: dict[str, list]
        _review_widgets: dict[str, list]

        @property
        def colors(self) -> dict[str, str]: ...

        def _configure(self, provider_id: str) -> None: ...
        def _open_homepage(self, url: str) -> None: ...
        def _open_selected_url(self, widget) -> None: ...
        def _kind_for_widget(self, widget) -> str | None: ...
        def _store_snapshot(self, widget) -> None: ...
        def _restore_snapshot(self, widget, kind: str) -> None: ...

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
            lambda url=provider.info.homepage: self._open_homepage(url),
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
        initial_urls: dict[str, str] = {}
        widget._gccc_urls = initial_urls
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
        detail_urls: dict[str, str] = {}
        widget._gccc_urls = detail_urls
        widget._gccc_number = number_entry
        button: ttk.Button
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
        value: int | str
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
        toggle = action_button(header, "▸" if collapsed else "▾", None)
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
        queue_urls: dict[str, str] = {}
        widget._gccc_urls = queue_urls
        argument_source = arguments or (lambda: (25,))
        load_button: ttk.Button
        load_button = action_button(controls, load_label, None)
        load_button.config(
            command=lambda: self._load_review_rows(
                provider, method, widget, load_button, load_label, empty_message,
                columns, argument_source,
            )
        )
        load_button.pack(side="right")
        toggle.config(command=lambda: self._toggle_queue(kind, controls, widget, toggle))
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

