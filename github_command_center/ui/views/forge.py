"""Forge view: collaboration state through interchangeable providers.

The rendering groups live in :mod:`forge_alerts` and :mod:`forge_queues`;
this module keeps the view lifecycle, scrolling, snapshots and the
browser/open boundary (``webbrowser`` is patched here by tests).
"""

from __future__ import annotations

import tkinter as tk
import webbrowser
from tkinter import ttk

from ..styles import ui_font
from .base import BaseView, action_button, card, empty_state
from .forge_alerts import ForgeAlertsMixin
from .forge_queues import ForgeQueuesMixin


class ForgeView(ForgeAlertsMixin, ForgeQueuesMixin, BaseView):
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

    def _configure(self, provider_id: str) -> None:
        self.app.open_forge_connections(provider_id)

    def _open_homepage(self, url: str) -> None:
        """Open a provider homepage; the facade owns the browser boundary."""
        webbrowser.open(url)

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
