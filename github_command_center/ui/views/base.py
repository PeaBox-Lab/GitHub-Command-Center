"""Shared view helpers for the command center UI.

All surfaces derive their colors from the active theme, so a theme change is
consistent across the shell, the cards and the specialist views.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from ...core.error_boundary import HANDLED_EXCEPTIONS
from ..styles import ui_font

HEALTH_COLORS = {
    "Ready": "#047857",
    "Needs attention": "#b45309",
    "Uncommitted work": "#b45309",
    "Ahead of remote": "#1d4ed8",
    "Behind remote": "#1d4ed8",
    "Unavailable": "#b91c1c",
}

# Same meanings on the dark badge background used by dark themes.
HEALTH_COLORS_DARK = {
    "Ready": "#34d399",
    "Needs attention": "#fbbf24",
    "Uncommitted work": "#fbbf24",
    "Ahead of remote": "#93c5fd",
    "Behind remote": "#93c5fd",
    "Unavailable": "#fca5a5",
}

# Git porcelain status codes are terse by design. The UI translates them into
# language a developer can act on without memorising the short codes.
_STATUS_NAMES = {
    "M": "Modified",
    "A": "Added",
    "D": "Deleted",
    "R": "Renamed",
    "C": "Copied",
    "U": "Unmerged",
    "T": "Type changed",
    "?": "Untracked",
    "!": "Ignored",
}


def _status_code(code: str) -> str:
    """Keep porcelain's meaningful spaces; only normalise length."""
    value = code or ""
    if not value.strip():
        return "??"
    return value if len(value) >= 2 else f"{value} "


def git_status_label(code: str) -> str:
    """Turn a two-character porcelain code into a readable status."""
    code = _status_code(code)
    staged, worktree = code[0], code[1]
    if staged == "?" and worktree == "?":
        return "Untracked"
    parts: list[str] = []
    if staged not in (" ", "?"):
        parts.append(f"Staged · {_STATUS_NAMES.get(staged, staged)}")
    if worktree not in (" ", "?"):
        parts.append(_STATUS_NAMES.get(worktree, worktree))
    return " + ".join(parts) if parts else "Clean"


def git_status_tone(code: str) -> str:
    """Return a treeview tag for a porcelain code."""
    code = _status_code(code)
    if "U" in code:
        return "conflict"
    if code[0:1] not in (" ", "?", ""):
        return "staged"
    if "D" in code:
        return "danger"
    return "worktree"


def colors(widget) -> dict[str, str]:
    """Resolve the active palette from any widget back to the shell."""
    app = widget.winfo_toplevel()
    palette = getattr(app, "theme", None)
    raw = palette.palette if palette else {}
    dark = bool(palette and palette.is_dark())
    return {
        "page": raw.get("bg", "#eef2f7"),
        "card": raw.get("card_bg", "#ffffff"),
        "border": raw.get("card_border", "#dbe3ef"),
        "text": raw.get("text", "#172033"),
        "muted": raw.get("muted", "#64748b"),
        "accent": raw.get("accent", "#4f46e5"),
        "accent_fg": raw.get("accent_fg", "#ffffff"),
        "success": raw.get("success", "#047857"),
        "warning": raw.get("warning", "#b45309"),
        "error": raw.get("error", "#b91c1c"),
        "soft": "#232a3d" if dark else "#eef2ff",
        "soft_text": "#c7d2fe" if dark else "#312e81",
        "soft_message": "#a5b4fc" if dark else "#4338ca",
        "badge_bg": "#13352c" if dark else "#ecfdf5",
        "code_bg": "#101827",
        "code_fg": "#dbeafe",
        "code_soft_bg": "#1e293b" if dark else "#f8fafc",
    }


class BaseView:
    # Background discovery rebuilds only views that opt in. A Forge panel with
    # loaded rows and typed input must survive an unrelated workspace scan.
    refreshes_on_discovery = False

    def __init__(self, app, parent):
        self.app = app
        self.parent = parent

    @property
    def colors(self) -> dict[str, str]:
        return colors(self.parent)

    def refresh(self) -> None:
        """Re-read state. Subclasses override."""

    def apply_theme(self) -> None:
        """Repaint the view container, then rebuild its content for the active palette."""
        root = getattr(self, "root", None)
        if root is not None:
            try:
                root.configure(bg=self.colors["page"])
            except tk.TclError:
                pass
        self.refresh()

    def safe(self, *args: str, default: str = "") -> str:
        try:
            return self.app.git(*args)
        except HANDLED_EXCEPTIONS as exc:  # Typed UI boundary: show, never crash
            self.app.set_status(f"Git error: {exc}")
            return default


def card(parent, title: str | None = None, subtitle: str | None = None, *, pad: int = 14):
    c = colors(parent)
    frame = tk.Frame(
        parent,
        bg=c["card"],
        highlightbackground=c["border"],
        highlightthickness=1,
    )
    if title:
        tk.Label(
            frame,
            text=title,
            bg=c["card"],
            fg=c["text"],
            font=ui_font(13, semibold=True),
        ).pack(anchor="w", padx=pad, pady=(pad, 2))
    if subtitle:
        tk.Label(
            frame,
            text=subtitle,
            bg=c["card"],
            fg=c["muted"],
            font=ui_font(9),
            wraplength=720,
            justify="left",
        ).pack(anchor="w", padx=pad, pady=(0, pad - 4))
    return frame


def section(parent, title: str, subtitle: str | None = None):
    c = colors(parent)
    frame = tk.Frame(parent, bg=c["page"])
    frame.pack(fill="x", pady=(4, 8))
    tk.Label(
        frame,
        text=title,
        bg=c["page"],
        fg=c["text"],
        font=ui_font(14, semibold=True),
    ).pack(anchor="w")
    if subtitle:
        tk.Label(
            frame,
            text=subtitle,
            bg=c["page"],
            fg=c["muted"],
            font=ui_font(9),
        ).pack(anchor="w", pady=(2, 0))
    return frame


def action_button(parent, text: str, command, *, primary: bool = False, danger: bool = False, width: int | None = None):
    style = "Danger.TButton" if danger else "Accent.TButton" if primary else "TButton"
    return ttk.Button(
        parent,
        text=text,
        command=command,
        style=style,
        width=width if width is not None else "",
    )


def empty_state(parent, title: str, message: str, *, action: str | None = None, command=None):
    c = colors(parent)
    frame = tk.Frame(
        parent,
        bg=c["card"],
        highlightbackground=c["border"],
        highlightthickness=1,
    )
    tk.Label(
        frame,
        text=title,
        bg=c["card"],
        fg=c["text"],
        font=ui_font(15, semibold=True),
    ).pack(pady=(26, 6))
    tk.Label(
        frame,
        text=message,
        bg=c["card"],
        fg=c["muted"],
        font=ui_font(10),
        wraplength=560,
        justify="center",
    ).pack(padx=24)
    if action and command:
        action_button(frame, action, command, primary=True).pack(pady=18)
    else:
        tk.Frame(frame, height=18, bg=c["card"]).pack()
    return frame


def status_badge(parent, text: str):
    c = colors(parent)
    dark = c["badge_bg"] == "#13352c"
    table = HEALTH_COLORS_DARK if dark else HEALTH_COLORS
    color = table.get(text, c["success"] if not dark else "#34d399")
    return tk.Label(
        parent,
        text=text,
        bg=c["badge_bg"],
        fg=color,
        font=ui_font(9, semibold=True),
        padx=8,
        pady=3,
    )


class _ScrollableTree(tk.Frame):
    """A Treeview in a grid frame with vertical/horizontal scrollbars.

    Delegates the Treeview API (insert/item/bind/configure/...) to the inner
    tree so existing callers keep working unchanged, while every modern
    table gains working scrollbars instead of clipping at small widths.
    """

    def __init__(self, parent, columns: tuple[str, ...], headings: dict[str, str], widths: dict[str, int] | None = None, height: int = 5):
        super().__init__(parent, bg=colors(parent)["card"])
        self.tree = ttk.Treeview(self, columns=columns, show="headings", selectmode="extended", height=height)
        for index, column in enumerate(columns):
            self.tree.heading(column, text=headings.get(column, column.title()))
            self.tree.column(
                column,
                width=(widths or {}).get(column, 160),
                anchor="w",
                stretch=index == len(columns) - 1,
            )
        vertical = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        horizontal = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

    def __getattr__(self, name):
        tree = self.__dict__.get("tree")
        if tree is None:
            raise AttributeError(name)
        return getattr(tree, name)

    def bind(self, sequence=None, func=None, add=None):  # noqa: A003 - Tk API parity
        tree = self.__dict__.get("tree")
        if tree is None:
            return super().bind(sequence, func, add)
        if func is None:
            return tree.bind(sequence)
        return tree.bind(sequence, func, add)

    def configure(self, *args, **kwargs):  # noqa: A003 - Tk API parity
        tree = self.__dict__.get("tree")
        if tree is None:
            return super().configure(*args, **kwargs)
        return tree.configure(*args, **kwargs)

    config = configure

    def focus_set(self):  # noqa: D102 - Tk API parity
        tree = self.__dict__.get("tree")
        if tree is None:
            return super().focus_set()
        return tree.focus_set()


def tree(parent, columns: tuple[str, ...], headings: dict[str, str], widths: dict[str, int] | None = None, height: int = 5):
    return _ScrollableTree(parent, columns, headings, widths, height=height)


def set_initial_sash(panedwindow, fraction: float = 0.55) -> None:
    """Place a ttk.Panedwindow sash once, before the user drags it.

    Without this the sash sits at the panes' minimum requested widths,
    which can starve the list pane at small window sizes.
    """
    try:
        panedwindow.update_idletasks()
        width = panedwindow.winfo_width()
        if width > 1:
            panedwindow.sashpos(0, int(width * fraction))
    except tk.TclError:
        pass


def scrollable_text(parent, **kwargs):
    """Return ``(frame, text)`` with vertical/horizontal scrollbars attached.

    The caller packs the frame; the text widget itself stays a plain
    ``tk.Text`` so existing insert/delete/get/configure calls are unchanged.
    """
    frame = tk.Frame(parent, bg=kwargs.get("bg", colors(parent)["card"]))
    text = tk.Text(frame, **kwargs)
    vertical = ttk.Scrollbar(frame, orient="vertical", command=text.yview)
    horizontal = ttk.Scrollbar(frame, orient="horizontal", command=text.xview)
    text.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
    text.grid(row=0, column=0, sticky="nsew")
    vertical.grid(row=0, column=1, sticky="ns")
    horizontal.grid(row=1, column=0, sticky="ew")
    frame.grid_columnconfigure(0, weight=1)
    frame.grid_rowconfigure(0, weight=1)
    return frame, text


class FlowRow(tk.Frame):
    """A button row that wraps to a new line when the window narrows."""

    def __init__(self, parent, **kwargs):
        kwargs.setdefault("bg", colors(parent)["card"])
        super().__init__(parent, **kwargs)
        self._buttons: list[tk.Widget] = []
        self._layout_signature: tuple | None = None
        self.bind("<Configure>", self._layout)

    def add(self, widget) -> tk.Widget:
        self._buttons.append(widget)
        self._layout()
        return widget

    def _layout(self, event=None) -> None:
        width = event.width if event is not None and event.width > 1 else self.winfo_width()
        if width <= 1 or not self._buttons:
            return
        rows: list[tuple[int, int]] = []
        row = col = x = 0
        for button in self._buttons:
            needed = button.winfo_reqwidth() + 8
            if x + needed > width and col:
                row += 1
                col = 0
                x = 0
            rows.append((row, col))
            x += needed
            col += 1
        signature = (width, tuple(rows))
        if signature == self._layout_signature:
            return
        self._layout_signature = signature
        for button in self._buttons:
            button.grid_forget()
        for button, (r, c) in zip(self._buttons, rows):
            button.grid(row=r, column=c, sticky="w", padx=(0, 6), pady=(0, 6))
