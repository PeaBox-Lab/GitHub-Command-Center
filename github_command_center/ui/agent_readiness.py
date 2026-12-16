"""Local-only detection of agent instruction files across the portfolio.

Scanning is pure filesystem work and only starts from a button press, off the
Tk thread. It never runs Git, calls a forge or changes a file.
"""

from __future__ import annotations
from github_command_center.ui.styles import ui_font, FONT_MONO

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from ..core.error_boundary import HANDLED_EXCEPTIONS
from .views.base import action_button, card, colors


class AgentReadinessCenter(tk.Toplevel):
    """Show which repositories are agent-enabled and why."""

    def __init__(self, app, _repo: object = None) -> None:
        super().__init__(app)
        self.app = app
        self.theme = app.theme
        service = getattr(app, "agent_configs", None)
        if service is None:
            from ..services.agent_config_service import AgentConfigService

            service = AgentConfigService()
        self.service: AgentConfigService = service
        self.title("Agent readiness")
        self.transient(app)
        self.geometry("980x620")
        self.minsize(820, 480)
        self.configure(bg=colors(self)["page"])
        self.summary = tk.StringVar(value="Agent config is local-only. Press Scan to inspect the portfolio.")
        self.detail = tk.StringVar()
        self.report = None
        self._build()

    def _build(self) -> None:
        c = colors(self)
        wrapper = tk.Frame(self, bg=c["page"])
        wrapper.pack(fill="both", expand=True, padx=16, pady=16)

        intro = card(
            wrapper,
            "Agent-enabled repositories",
            "Detects AGENTS.md, CLAUDE.md, .claude/, Copilot, Cursor, Aider, Gemini and Windsurf instructions. Detection reads only the working tree; no Git command, sign-in or network call is involved.",
        )
        intro.pack(fill="x")

        controls = card(wrapper, "Portfolio scan")
        controls.pack(fill="x", pady=(10, 0))
        row = tk.Frame(controls, bg=c["card"])
        row.pack(fill="x", padx=14, pady=(0, 10))
        action_button(row, "Scan", self._scan, primary=True).pack(side="left", padx=(0, 4))
        action_button(row, "Export JSON", self._export).pack(side="left", padx=4)
        tk.Label(
            row,
            textvariable=self.summary,
            bg=c["card"],
            fg=c["muted"],
            font=ui_font(9),
        ).pack(side="right")

        body = card(wrapper, "Results")
        body.pack(fill="both", expand=True, pady=(10, 0))
        container = tk.Frame(body, bg=c["card"])
        container.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(
            container,
            columns=("name", "enabled", "agents", "configs", "path"),
            show="headings",
            height=14,
        )
        for key, text, width in (
            ("name", "Repository", 180),
            ("enabled", "Agent-enabled", 120),
            ("agents", "Agents", 220),
            ("configs", "Config files", 300),
            ("path", "Path", 260),
        ):
            self.tree.heading(key, text=text)
            self.tree.column(key, width=width, anchor="w")
        self.tree.tag_configure("enabled", foreground="#047857")
        self.tree.tag_configure("none", foreground="#64748b")
        self.tree.tag_configure("error", foreground="#b91c1c")
        scroll = ttk.Scrollbar(container, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True, padx=(14, 0), pady=14)
        scroll.pack(side="right", fill="y", pady=14)
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._show_detail())
        tk.Label(
            body,
            textvariable=self.detail,
            bg=c["card"],
            fg=c["muted"],
            font=(FONT_MONO, 9),
            wraplength=880,
            justify="left",
        ).pack(fill="x", padx=14, pady=(0, 12))

    def _scan(self) -> None:
        if not self.app.repositories:
            messagebox.showinfo("Agent readiness", "No repositories found in this workspace.", parent=self)
            return
        self.summary.set("Scanning local agent configuration in the background…")
        self.app.set_status("Scanning agent configuration…")
        try:
            self.app.run_agent_scan(
                lambda: self.service.scan_all(self.app.repositories),
                on_done=self._show_report,
            )
        except HANDLED_EXCEPTIONS as exc:
            messagebox.showerror("Agent readiness", str(exc), parent=self)

    def _show_report(self, report, error: str | None) -> None:
        if error:
            self.summary.set(f"Scan failed: {error}")
            self.app.set_status(f"Agent scan failed: {error}")
            messagebox.showerror("Agent readiness", error, parent=self)
            return
        self.report = report
        self.tree.delete(*self.tree.get_children())
        for index, item in enumerate(report.repositories):
            files = ", ".join(entry.path for entry in item.configs)
            tag = "error" if item.error else ("enabled" if item.enabled else "none")
            self.tree.insert(
                "",
                "end",
                iid=str(index),
                values=(
                    item.name,
                    "yes" if item.enabled else "no",
                    item.summary if not item.error else "unavailable",
                    files or "—",
                    item.repo,
                ),
                tags=(tag,),
            )
        self.summary.set(report.summary)
        self.app.set_status(report.summary)

    def _show_detail(self) -> None:
        selection = self.tree.selection()
        if not selection or self.report is None:
            return
        try:
            index = int(selection[0])
        except ValueError:
            return
        if index >= len(self.report.repositories):
            return
        item = self.report.repositories[index]
        if item.error:
            self.detail.set(item.error)
            return
        lines = [f"{entry.agent}: {entry.path} ({entry.kind})" for entry in item.configs]
        self.detail.set("\n".join(lines) or "No agent instruction files found.")

    def _export(self) -> None:
        if self.report is None:
            messagebox.showinfo("Agent readiness", "Scan the portfolio first.", parent=self)
            return
        target = filedialog.asksaveasfilename(
            parent=self,
            title="Export agent readiness",
            defaultextension=".json",
            initialfile="agent-readiness.json",
            filetypes=[("JSON", "*.json"), ("All files", "*.*")],
        )
        if not target:
            return
        try:
            Path(target).write_text(self.report.to_json(), encoding="utf-8")
        except HANDLED_EXCEPTIONS as exc:
            messagebox.showerror("Agent readiness", str(exc), parent=self)
            return
        self.app.set_status(f"Agent readiness report saved to {target}")


__all__ = ["AgentReadinessCenter"]
