"""Agent attribution across local repositories, read from commit trailers.

Analysis starts only from a button press and runs off the Tk thread. It issues
read-only Git commands and never contacts a forge.
"""

from __future__ import annotations
from github_command_center.ui.styles import ui_font, FONT_MONO

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from ..core.error_boundary import HANDLED_EXCEPTIONS
from .views.base import action_button, card, colors


class AgentAttributionCenter(tk.Toplevel):
    """Show the share of recent commits authored or assisted by coding agents."""

    def __init__(self, app, _repo: object = None) -> None:
        super().__init__(app)
        self.app = app
        self.theme = app.theme
        self.service = getattr(app, "agent_attribution", None)
        if self.service is None:
            from ..services.agent_attribution_service import AgentAttributionService

            self.service = AgentAttributionService()
        self.title("Agent attribution")
        self.transient(app)
        self.geometry("1040x640")
        self.minsize(860, 500)
        self.configure(bg=colors(self)["page"])
        self.limit = tk.StringVar(value="200")
        self.summary = tk.StringVar(value="Local commit trailers only. Press Analyze to measure the portfolio.")
        self.detail = tk.StringVar()
        self.report = None
        self._build()

    def _build(self) -> None:
        c = colors(self)
        wrapper = tk.Frame(self, bg=c["page"])
        wrapper.pack(fill="both", expand=True, padx=16, pady=16)

        intro = card(
            wrapper,
            "Agent-authored commits",
            "Reads Co-authored-by, Generated-by, Authored-by and Assisted-by trailers plus bot authors from local commit history. No forge, sign-in or network call is made, and nothing is changed.",
        )
        intro.pack(fill="x")

        controls = card(wrapper, "Analysis")
        controls.pack(fill="x", pady=(10, 0))
        row = tk.Frame(controls, bg=c["card"])
        row.pack(fill="x", padx=14, pady=(0, 10))
        tk.Label(row, text="Commits per repo", bg=c["card"], fg=c["muted"], font=ui_font(9)).pack(
            side="left"
        )
        tk.Entry(row, textvariable=self.limit, width=8, font=ui_font(10)).pack(side="left", padx=(5, 12))
        action_button(row, "Analyze", self._analyze, primary=True).pack(side="left", padx=(0, 4))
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
            columns=("name", "commits", "agent", "percent", "agents", "files", "last"),
            show="headings",
            height=14,
        )
        for key, text, width in (
            ("name", "Repository", 150),
            ("commits", "Commits", 80),
            ("agent", "Agent commits", 100),
            ("percent", "Agent %", 80),
            ("agents", "Agents", 230),
            ("files", "Files touched", 100),
            ("last", "Last agent commit", 130),
        ):
            self.tree.heading(key, text=text)
            self.tree.column(key, width=width, anchor="w")
        self.tree.tag_configure("high", foreground="#047857")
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
            wraplength=900,
            justify="left",
        ).pack(fill="x", padx=14, pady=(0, 12))

    def _limit(self) -> int:
        try:
            return max(1, min(2000, int(self.limit.get().strip())))
        except ValueError:
            return 200

    def _analyze(self) -> None:
        if not self.app.repositories:
            messagebox.showinfo("Agent attribution", "No repositories found in this workspace.", parent=self)
            return
        service = self.service
        limit = self._limit()

        def action():
            service.limit = limit
            return service.analyze_all(self.app.repositories)

        self.summary.set("Analyzing local commit history in the background…")
        self.app.set_status("Analyzing agent attribution…")
        try:
            self.app.run_agent_analysis(action, on_done=self._show_report)
        except HANDLED_EXCEPTIONS as exc:
            messagebox.showerror("Agent attribution", str(exc), parent=self)

    def _show_report(self, report, error: str | None) -> None:
        if error:
            self.summary.set(f"Analysis failed: {error}")
            self.app.set_status(f"Agent analysis failed: {error}")
            messagebox.showerror("Agent attribution", error, parent=self)
            return
        self.report = report
        self.tree.delete(*self.tree.get_children())
        for index, item in enumerate(report.repositories):
            tag = "error" if item.error else ("high" if item.agent_commits else "none")
            self.tree.insert(
                "",
                "end",
                iid=str(index),
                values=(
                    item.name,
                    item.total_commits,
                    item.agent_commits,
                    f"{item.percent:.1f}%",
                    ", ".join(item.agents) if item.agents else ("unavailable" if item.error else "—"),
                    item.files_touched,
                    item.last_agent_commit or "—",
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
        self.detail.set("\n".join(item.samples) or "No agent-authored commits in range.")

    def _export(self) -> None:
        if self.report is None:
            messagebox.showinfo("Agent attribution", "Analyze the portfolio first.", parent=self)
            return
        target = filedialog.asksaveasfilename(
            parent=self,
            title="Export agent attribution",
            defaultextension=".json",
            initialfile="agent-attribution.json",
            filetypes=[("JSON", "*.json"), ("All files", "*.*")],
        )
        if not target:
            return
        try:
            Path(target).write_text(self.report.to_json(), encoding="utf-8")
        except HANDLED_EXCEPTIONS as exc:
            messagebox.showerror("Agent attribution", str(exc), parent=self)
            return
        self.app.set_status(f"Agent attribution report saved to {target}")


__all__ = ["AgentAttributionCenter"]
