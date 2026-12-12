"""Desktop viewer for the local MCP tool-call audit trail.

Reading the log is local-only and runs off the Tk thread. The viewer never
starts the MCP server, changes a repository or calls a forge.
"""

from __future__ import annotations
from github_command_center.ui.styles import ui_font, FONT_MONO

import json
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from ..core.error_boundary import HANDLED_EXCEPTIONS
from ..services.mcp_audit_service import McpAuditService
from .views.base import action_button, card, colors


class McpAuditCenter(tk.Toplevel):
    """Show sanitized, human-reviewable MCP activity from this machine."""

    def __init__(self, app, _repo: object = None) -> None:
        super().__init__(app)
        self.app = app
        self.service = getattr(app, "mcp_audit", None) or McpAuditService()
        self.title("MCP activity")
        self.transient(app)
        self.geometry("1100x680")
        self.minsize(920, 540)
        self.configure(bg=colors(self)["page"])
        self.summary = tk.StringVar(value="Local tool-call audit log. Nothing here is sent anywhere.")
        self.detail = tk.StringVar()
        self.report = None
        self._build()
        self._refresh()

    def _build(self) -> None:
        c = colors(self)
        wrapper = tk.Frame(self, bg=c["page"])
        wrapper.pack(fill="both", expand=True, padx=16, pady=16)

        intro = card(
            wrapper,
            "MCP activity on this machine",
            "Each line records a tool call made to the local MCP server. Arguments are shortened, secrets are masked and approval tokens are never written. This is an audit trail, not telemetry.",
        )
        intro.pack(fill="x")

        controls = card(wrapper, "Audit log")
        controls.pack(fill="x", pady=(10, 0))
        row = tk.Frame(controls, bg=c["card"])
        row.pack(fill="x", padx=14, pady=(0, 10))
        action_button(row, "Refresh", self._refresh, primary=True).pack(side="left", padx=(0, 4))
        action_button(row, "Export JSON", self._export).pack(side="left", padx=4)
        action_button(row, "Clear log...", self._clear).pack(side="left", padx=4)
        tk.Label(
            row,
            textvariable=self.summary,
            bg=c["card"],
            fg=c["muted"],
            font=ui_font(9),
        ).pack(side="right")

        results = card(wrapper, "Tool calls")
        results.pack(fill="both", expand=True, pady=(10, 0))
        container = tk.Frame(results, bg=c["card"])
        container.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(
            container,
            columns=("time", "client", "tool", "outcome", "approval", "ms", "arguments"),
            show="headings",
            height=12,
        )
        for key, text, width in (
            ("time", "Time (UTC)", 165),
            ("client", "Client", 110),
            ("tool", "Tool", 190),
            ("outcome", "Outcome", 120),
            ("approval", "Approval", 110),
            ("ms", "ms", 60),
            ("arguments", "Arguments", 330),
        ):
            self.tree.heading(key, text=text)
            self.tree.column(key, width=width, anchor="w")
        self.tree.tag_configure("error", foreground="#b91c1c")
        self.tree.tag_configure("approval", foreground="#b45309")
        scroll = ttk.Scrollbar(container, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True, padx=(14, 0), pady=14)
        scroll.pack(side="right", fill="y", pady=14)
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._show_detail())

        detail_card = card(wrapper, "Selected call")
        detail_card.pack(fill="x", pady=(10, 0))
        tk.Label(
            detail_card,
            textvariable=self.detail,
            bg=c["card"],
            fg=c["muted"],
            font=(FONT_MONO, 9),
            wraplength=980,
            justify="left",
        ).pack(fill="both", padx=14, pady=(0, 12))

    def _refresh(self) -> None:
        self.summary.set("Reading the local audit log in the background...")
        try:
            self.app.run_mcp_audit_read(lambda: self.service.read(limit=500), on_done=self._show_report)
        except HANDLED_EXCEPTIONS as exc:
            messagebox.showerror("MCP activity", str(exc), parent=self)

    def _show_report(self, report, error: str | None) -> None:
        if error:
            self.summary.set(f"Audit read failed: {error}")
            self.app.set_status(f"MCP audit read failed: {error}")
            messagebox.showerror("MCP activity", error, parent=self)
            return
        self.report = report
        self.tree.delete(*self.tree.get_children())
        for index, entry in enumerate(report.entries):
            arguments = json.dumps(entry.arguments, ensure_ascii=False, sort_keys=True)
            tag = "approval" if entry.approval == "required" else "error" if entry.outcome == "error" else ""
            self.tree.insert(
                "",
                "end",
                iid=str(index),
                values=(
                    entry.timestamp,
                    entry.client,
                    entry.tool,
                    entry.outcome,
                    entry.approval,
                    entry.duration_ms,
                    arguments[:300],
                ),
                tags=(tag,) if tag else (),
            )
        self.summary.set(report.summary)
        self.app.set_status(report.summary)
        self.detail.set("Select a tool call to see the full sanitized arguments and any error.")

    def _show_detail(self) -> None:
        selection = self.tree.selection()
        if not selection or self.report is None:
            return
        try:
            index = int(selection[0])
        except ValueError:
            return
        if index >= len(self.report.entries):
            return
        entry = self.report.entries[index]
        arguments = json.dumps(entry.arguments, ensure_ascii=False, indent=2, sort_keys=True)
        error = f"\nError: {entry.error}" if entry.error else ""
        self.detail.set(
            f"{entry.tool} from {entry.client} at {entry.timestamp}\n"
            f"Outcome: {entry.outcome}; approval: {entry.approval}; duration: {entry.duration_ms} ms\n"
            f"Arguments:\n{arguments}{error}"
        )

    def _export(self) -> None:
        if self.report is None:
            messagebox.showinfo("MCP activity", "Refresh the audit log first.", parent=self)
            return
        target = filedialog.asksaveasfilename(
            parent=self,
            title="Export MCP audit log",
            defaultextension=".json",
            initialfile="mcp-audit.json",
            filetypes=[("JSON", "*.json"), ("All files", "*.*")],
        )
        if not target:
            return
        try:
            Path(target).write_text(self.report.to_json(), encoding="utf-8")
        except HANDLED_EXCEPTIONS as exc:
            messagebox.showerror("MCP activity", str(exc), parent=self)
            return
        self.app.set_status(f"MCP audit log saved to {target}")

    def _clear(self) -> None:
        if not messagebox.askyesno("Clear audit log", "Delete the local MCP audit log?", parent=self):
            return
        try:
            self.service.clear()
        except HANDLED_EXCEPTIONS as exc:
            messagebox.showerror("MCP activity", str(exc), parent=self)
            return
        self.app.set_status("Local MCP audit log cleared")
        self._refresh()


__all__ = ["McpAuditCenter"]
