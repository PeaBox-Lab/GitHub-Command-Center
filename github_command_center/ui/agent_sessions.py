"""Local-only view of recent coding-agent sessions found in local logs.

Scanning starts only from a button press and runs off the Tk thread. The panel
never inspects processes, runs Git, launches an agent or calls a forge.
"""

from __future__ import annotations
from github_command_center.ui.styles import ui_font, FONT_MONO

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from ..core.error_boundary import HANDLED_EXCEPTIONS
from ..services.agent_session_service import AgentSessionService
from .views.base import action_button, card, colors


class AgentSessionsCenter(tk.Toplevel):
    """Show recent local agent activity with explicit source attribution."""

    def __init__(self, app, _repo: object = None) -> None:
        super().__init__(app)
        self.app = app
        self.theme = app.theme
        service = getattr(app, "agent_sessions", None)
        if service is None:
            service = AgentSessionService(
                extra_roots=(app.prefs.get("agent_log_roots") if hasattr(app, "prefs") else ()) or ()
            )
        self.service: AgentSessionService = service
        self.title("Agent sessions")
        self.transient(app)
        self.geometry("1120x720")
        self.minsize(940, 580)
        self.configure(bg=colors(self)["page"])
        self.summary = tk.StringVar(
            value="GCC reads local logs only. A listed session is not necessarily still running."
        )
        self.detail = tk.StringVar()
        self.report = None
        self._build()

    def _build(self) -> None:
        c = colors(self)
        wrapper = tk.Frame(self, bg=c["page"])
        wrapper.pack(fill="both", expand=True, padx=16, pady=16)

        intro = card(
            wrapper,
            "Recent agent activity",
            "Tails Claude Code, Codex, Copilot, Gemini and Aider logs plus folders you add. Excerpts are shortened and obvious secrets are masked. This is file activity, not live process status; nothing is launched or changed.",
        )
        intro.pack(fill="x")

        controls = card(wrapper, "Local log sources")
        controls.pack(fill="x", pady=(10, 0))
        row = tk.Frame(controls, bg=c["card"])
        row.pack(fill="x", padx=14, pady=(0, 10))
        action_button(row, "Scan logs", self._scan, primary=True).pack(side="left", padx=(0, 4))
        action_button(row, "Add folder...", self._add_source).pack(side="left", padx=4)
        action_button(row, "Remove folder", self._remove_source).pack(side="left", padx=4)
        action_button(row, "Export JSON", self._export).pack(side="left", padx=4)
        tk.Label(
            row,
            textvariable=self.summary,
            bg=c["card"],
            fg=c["muted"],
            font=ui_font(9),
        ).pack(side="right")

        results = card(wrapper, "Sessions")
        results.pack(fill="both", expand=True, pady=(10, 0))
        container = tk.Frame(results, bg=c["card"])
        container.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(
            container,
            columns=("agent", "session", "repo", "activity", "events", "title"),
            show="headings",
            height=11,
        )
        for key, text, width in (
            ("agent", "Agent", 120),
            ("session", "Session", 120),
            ("repo", "Repository", 130),
            ("activity", "Last activity", 160),
            ("events", "Events", 70),
            ("title", "First prompt / message", 320),
        ):
            self.tree.heading(key, text=text)
            self.tree.column(key, width=width, anchor="w")
        self.tree.tag_configure("matched", foreground="#047857")
        self.tree.tag_configure("unassigned", foreground="#64748b")
        scroll = ttk.Scrollbar(container, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True, padx=(14, 0), pady=14)
        scroll.pack(side="right", fill="y", pady=14)
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._show_detail())

        lower = tk.Frame(wrapper, bg=c["page"])
        lower.pack(fill="x", pady=(10, 0))
        detail_card = card(lower, "Selected session")
        detail_card.pack(side="left", fill="both", expand=True, padx=(0, 4))
        tk.Label(
            detail_card,
            textvariable=self.detail,
            bg=c["card"],
            fg=c["muted"],
            font=(FONT_MONO, 9),
            wraplength=560,
            justify="left",
        ).pack(fill="both", expand=True, padx=14, pady=(0, 12))

        source_card = card(lower, "Scan sources")
        source_card.pack(side="left", fill="both", expand=True, padx=(4, 0))
        source_frame = tk.Frame(source_card, bg=c["card"])
        source_frame.pack(fill="both", expand=True)
        self.source_tree = ttk.Treeview(
            source_frame,
            columns=("agent", "root", "files", "sessions", "issue"),
            show="headings",
            height=5,
        )
        for key, text, width in (
            ("agent", "Source", 110),
            ("root", "Folder", 250),
            ("files", "Files", 55),
            ("sessions", "Sessions", 70),
            ("issue", "Issue", 180),
        ):
            self.source_tree.heading(key, text=text)
            self.source_tree.column(key, width=width, anchor="w")
        self.source_tree.tag_configure("issue", foreground="#b91c1c")
        source_scroll = ttk.Scrollbar(source_frame, orient="vertical", command=self.source_tree.yview)
        self.source_tree.configure(yscrollcommand=source_scroll.set)
        self.source_tree.pack(side="left", fill="both", expand=True, padx=(14, 0), pady=10)
        source_scroll.pack(side="right", fill="y", pady=10)
        self.source_tree.bind("<<TreeviewSelect>>", lambda _e: self._show_source_detail())

    def _scan(self) -> None:
        self.summary.set("Reading local agent logs in the background...")
        self.app.set_status("Scanning local agent sessions...")
        try:
            self.app.run_agent_session_scan(
                lambda: self.service.scan_all(self.app.repositories),
                on_done=self._show_report,
            )
        except HANDLED_EXCEPTIONS as exc:
            messagebox.showerror("Agent sessions", str(exc), parent=self)

    def _show_report(self, report, error: str | None) -> None:
        if error:
            self.summary.set(f"Scan failed: {error}")
            self.app.set_status(f"Agent session scan failed: {error}")
            messagebox.showerror("Agent sessions", error, parent=self)
            return
        self.report = report
        self.tree.delete(*self.tree.get_children())
        for index, session in enumerate(report.sessions):
            tag = "matched" if session.repo != "Unassigned" else "unassigned"
            self.tree.insert(
                "",
                "end",
                iid=str(index),
                values=(
                    session.agent,
                    session.session,
                    session.repo,
                    session.last_activity,
                    session.events,
                    session.title,
                ),
                tags=(tag,),
            )
        self.source_tree.delete(*self.source_tree.get_children())
        for index, source in enumerate(report.sources):
            self.source_tree.insert(
                "",
                "end",
                iid=str(index),
                values=(source.agent, source.root, source.files, source.sessions, source.error or "-"),
                tags=("issue",) if source.error else (),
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
        if index >= len(self.report.sessions):
            return
        session = self.report.sessions[index]
        self.detail.set(
            f"{session.excerpt or session.title}\nSource: {session.path}\nLast file activity: {session.modified or session.last_activity}"
        )

    def _show_source_detail(self) -> None:
        selection = self.source_tree.selection()
        if not selection or self.report is None:
            return
        try:
            index = int(selection[0])
        except ValueError:
            return
        if index >= len(self.report.sources):
            return
        source = self.report.sources[index]
        issue = f"\nIssue: {source.error}" if source.error else ""
        self.detail.set(f"{source.agent}\n{source.root}\nFiles: {source.files}{issue}")

    def _custom_roots(self) -> list[str]:
        values = self.app.prefs.get("agent_log_roots") or []
        return [str(value) for value in values if str(value).strip()]

    def _persist_roots(self, roots: list[str]) -> None:
        self.app.prefs = self.app._preferences.update(agent_log_roots=roots)
        self.service.set_extra_roots(roots)

    def _add_source(self) -> None:
        selected = filedialog.askdirectory(parent=self, title="Add local agent log folder")
        if not selected:
            return
        root = str(Path(selected).expanduser().resolve())
        roots = self._custom_roots()
        if root in roots:
            self.summary.set("That folder is already in the local source list.")
            return
        roots.append(root)
        try:
            self._persist_roots(roots)
        except HANDLED_EXCEPTIONS as exc:
            messagebox.showerror("Agent sessions", str(exc), parent=self)
            return
        self.summary.set(f"Added local source: {root}. Press Scan logs to read it.")
        self.app.set_status(f"Agent log source added: {root}")

    def _remove_source(self) -> None:
        selection = self.source_tree.selection()
        if not selection or self.report is None:
            messagebox.showinfo("Agent sessions", "Choose a source first, then scan again.", parent=self)
            return
        try:
            index = int(selection[0])
        except ValueError:
            return
        if index >= len(self.report.sources):
            return
        source = self.report.sources[index]
        if not source.agent.startswith("Custom: "):
            messagebox.showinfo("Agent sessions", "Built-in sources cannot be removed.", parent=self)
            return
        if not messagebox.askyesno(
            "Remove source", f"Stop scanning {source.root}?", parent=self
        ):
            return
        roots = [item for item in self._custom_roots() if str(Path(item).expanduser()) != source.root]
        try:
            self._persist_roots(roots)
        except HANDLED_EXCEPTIONS as exc:
            messagebox.showerror("Agent sessions", str(exc), parent=self)
            return
        self.summary.set("Source removed. Press Scan logs to refresh results.")
        self.app.set_status("Agent log source removed")

    def _export(self) -> None:
        if self.report is None:
            messagebox.showinfo("Agent sessions", "Scan the local logs first.", parent=self)
            return
        target = filedialog.asksaveasfilename(
            parent=self,
            title="Export agent sessions",
            defaultextension=".json",
            initialfile="agent-sessions.json",
            filetypes=[("JSON", "*.json"), ("All files", "*.*")],
        )
        if not target:
            return
        try:
            Path(target).write_text(self.report.to_json(), encoding="utf-8")
        except HANDLED_EXCEPTIONS as exc:
            messagebox.showerror("Agent sessions", str(exc), parent=self)
            return
        self.app.set_status(f"Agent session report saved to {target}")


__all__ = ["AgentSessionsCenter"]
