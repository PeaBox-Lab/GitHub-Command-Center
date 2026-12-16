"""Forge view: aggregated forge alerts panel.

Rendered as a mixin of :class:`forge.ForgeView`; alerts load only when
the user asks, and each forge is reported separately.
"""

from __future__ import annotations

import tkinter as tk
from typing import TYPE_CHECKING, Any

from ..styles import ui_font
from .base import action_button, card, tree


class ForgeAlertsMixin:
    if TYPE_CHECKING:
        # Supplied by ForgeView (facade) when the mixin is composed.
        app: Any
        _content: Any
        _alert_report: Any
        _alert_error: str
        _alerts_tree: Any
        _alerts_button: Any
        _alert_status: Any

        @property
        def colors(self) -> dict[str, str]: ...

        def _show_errors(self) -> None: ...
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

