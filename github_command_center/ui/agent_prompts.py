"""Local prompt recipes for agent workflows.

The library stores non-secret JSON only. It renders text and previews a
suggested argv command, but never starts an agent or calls a forge.
"""

from __future__ import annotations
from github_command_center.ui.styles import ui_font, FONT_MONO

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from ..core.error_boundary import HANDLED_EXCEPTIONS
from ..services.agent_prompt_service import (
    AGENT_LABELS,
    AgentPrompt,
    AgentPromptService,
)
from .views.base import action_button, card, colors


class AgentPromptLibraryCenter(tk.Toplevel):
    """Create, reuse and share local agent prompt recipes."""

    def __init__(self, app, _repo: object = None) -> None:
        super().__init__(app)
        self.app = app
        self.theme = app.theme
        service = getattr(app, "agent_prompts", None)
        if service is None:
            service = AgentPromptService()
        self.service: AgentPromptService = service
        self.title("Agent prompt library")
        self.transient(app)
        self.geometry("1100x700")
        self.minsize(940, 560)
        self.configure(bg=colors(self)["page"])

        self.name = tk.StringVar()
        self.agent = tk.StringVar(value="generic")
        self.tags = tk.StringVar()
        self.description = tk.StringVar()
        self.scope_local = tk.BooleanVar(value=False)
        self.context_task = tk.StringVar()
        self.status = tk.StringVar(value="Prompts stay local. No agent is launched from this window.")
        self.repo = str(app.repo or "")
        self.prompts: list[AgentPrompt] = []
        self._build()
        self._refresh_list()

    def _build(self) -> None:
        c = colors(self)
        wrapper = tk.Frame(self, bg=c["page"])
        wrapper.pack(fill="both", expand=True, padx=16, pady=16)

        intro = card(
            wrapper,
            "Reusable agent prompts",
            "Save prompts with {{repo}}, {{branch}}, {{task}} and {{name}} placeholders. Recipes can be global or tied to one repository. Previews are argv-only suggestions; copy them into a terminal you control.",
        )
        intro.pack(fill="x")

        main = tk.Frame(wrapper, bg=c["page"])
        main.pack(fill="both", expand=True, pady=(10, 0))
        main.columnconfigure(0, weight=2, minsize=320)
        main.columnconfigure(1, weight=3, minsize=520)
        main.rowconfigure(0, weight=1)

        left = card(main, "Saved prompts")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        column = tk.Frame(left, bg=c["card"])
        column.pack(fill="both", expand=True)
        buttons = tk.Frame(column, bg=c["card"])
        buttons.pack(fill="x", padx=14, pady=(0, 8))
        action_button(buttons, "New", self._new, primary=True).pack(side="left", padx=(0, 4))
        action_button(buttons, "Delete", self._delete).pack(side="left", padx=4)
        action_button(buttons, "Import", self._import).pack(side="left", padx=4)
        action_button(buttons, "Export", self._export).pack(side="left", padx=4)
        self.list_tree = ttk.Treeview(
            column,
            columns=("name", "agent", "scope"),
            show="headings",
            height=12,
        )
        for key, text, width in (
            ("name", "Prompt", 170),
            ("agent", "Agent", 90),
            ("scope", "Scope", 190),
        ):
            self.list_tree.heading(key, text=text)
            self.list_tree.column(key, width=width, anchor="w")
        self.list_tree.pack(fill="both", expand=True, padx=14, pady=(0, 8))
        self.list_tree.bind("<<TreeviewSelect>>", lambda _e: self._load_selected())
        tk.Label(
            column,
            textvariable=self.status,
            bg=c["card"],
            fg=c["muted"],
            font=ui_font(9),
            wraplength=320,
            justify="left",
        ).pack(fill="x", padx=14, pady=(0, 12))

        right = card(main, "Editor")
        right.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        body = tk.Frame(right, bg=c["card"])
        body.pack(fill="both", expand=True)

        fields = tk.Frame(body, bg=c["card"])
        fields.pack(fill="x", padx=14, pady=(0, 8))
        tk.Label(fields, text="Name", bg=c["card"], fg=c["muted"], font=ui_font(9)).grid(
            row=0, column=0, sticky="w"
        )
        self.name_entry = tk.Entry(fields, textvariable=self.name, width=26, font=ui_font(10))
        self.name_entry.grid(
            row=0, column=1, sticky="w", padx=(6, 16)
        )
        tk.Label(fields, text="Agent", bg=c["card"], fg=c["muted"], font=ui_font(9)).grid(
            row=0, column=2, sticky="w"
        )
        choices = [AGENT_LABELS[key] for key in AGENT_LABELS]
        self.agent_combo = ttk.Combobox(
            fields, textvariable=self.agent, values=choices, state="readonly", width=16
        )
        self.agent_combo.grid(row=0, column=3, sticky="w", padx=(6, 0))
        tk.Label(fields, text="Tags", bg=c["card"], fg=c["muted"], font=ui_font(9)).grid(
            row=1, column=0, sticky="w", pady=(6, 0)
        )
        tk.Entry(fields, textvariable=self.tags, width=26, font=ui_font(10)).grid(
            row=1, column=1, sticky="w", padx=(6, 16), pady=(6, 0)
        )
        tk.Label(fields, text="Description", bg=c["card"], fg=c["muted"], font=ui_font(9)).grid(
            row=1, column=2, sticky="w", pady=(6, 0)
        )
        tk.Entry(fields, textvariable=self.description, width=28, font=ui_font(10)).grid(
            row=1, column=3, sticky="w", padx=(6, 0), pady=(6, 0)
        )
        tk.Checkbutton(
            fields,
            text="This repository only",
            variable=self.scope_local,
            bg=c["card"],
            fg=c["muted"],
            selectcolor=c["soft"],
            font=ui_font(9),
        ).grid(row=2, column=1, columnspan=2, sticky="w", pady=(6, 0))

        tk.Label(
            body, text="Prompt", bg=c["card"], fg=c["muted"], font=ui_font(9)
        ).pack(anchor="w", padx=14)
        self.prompt_text = tk.Text(body, height=8, wrap="word", font=(FONT_MONO, 10))
        self.prompt_text.pack(fill="both", expand=True, padx=14, pady=(2, 8))

        context = tk.Frame(body, bg=c["card"])
        context.pack(fill="x", padx=14, pady=(0, 6))
        tk.Label(context, text="Task", bg=c["card"], fg=c["muted"], font=ui_font(9)).pack(
            side="left"
        )
        tk.Entry(context, textvariable=self.context_task, width=24, font=ui_font(10)).pack(
            side="left", padx=(5, 10)
        )
        action_button(context, "Save prompt", self._save, primary=True).pack(side="left", padx=(0, 4))
        action_button(context, "Preview", self._preview).pack(side="left", padx=4)
        action_button(context, "Copy prompt", self._copy_prompt).pack(side="left", padx=4)
        action_button(context, "Copy command", self._copy_command).pack(side="left", padx=4)

        preview = tk.Frame(body, bg=c["card"])
        preview.pack(fill="x", padx=14, pady=(0, 12))
        tk.Label(preview, text="Rendered", bg=c["card"], fg=c["muted"], font=ui_font(9)).pack(
            anchor="w"
        )
        self.rendered = tk.Text(preview, height=3, wrap="word", font=(FONT_MONO, 9))
        self.rendered.pack(fill="x", pady=(2, 6))
        tk.Label(preview, text="Suggested command", bg=c["card"], fg=c["muted"], font=ui_font(9)).pack(
            anchor="w"
        )
        self.command_text = tk.Text(preview, height=2, wrap="word", font=(FONT_MONO, 9))
        self.command_text.pack(fill="x", pady=(2, 0))

    # ------------------------------------------------------------ prompt state
    def _current_prompt(self) -> AgentPrompt | None:
        selection = self.list_tree.selection()
        if not selection:
            return None
        key = str(selection[0])
        return next((item for item in self.prompts if self._key(item) == key), None)

    @staticmethod
    def _key(prompt: AgentPrompt) -> str:
        return f"{prompt.name.casefold()}|{prompt.scope.casefold()}"

    def _refresh_list(self) -> None:
        self.prompts = self.service.for_scope(self.repo)
        self.list_tree.delete(*self.list_tree.get_children())
        if not self.prompts:
            self.list_tree.insert(
                "",
                "end",
                iid="__empty__",
                values=("", "", "No prompts yet - choose New"),
            )
        for item in self.prompts:
            scope = "This repository" if item.scope else "All repositories"
            self.list_tree.insert(
                "",
                "end",
                iid=self._key(item),
                values=(item.name, AGENT_LABELS.get(item.agent, item.agent), scope),
            )
        self.status.set(f"{len(self.prompts)} prompt(s) available for this workspace")

    def _load_selected(self) -> None:
        item = self._current_prompt()
        if item is None:
            return
        self.name.set(item.name)
        self.agent.set(AGENT_LABELS.get(item.agent, item.agent))
        self.tags.set(", ".join(item.tags))
        self.description.set(item.description)
        self.scope_local.set(bool(item.scope))
        self.prompt_text.delete("1.0", "end")
        self.prompt_text.insert("1.0", item.prompt)
        self._preview()

    def _new(self) -> None:
        self.list_tree.selection_remove(*self.list_tree.selection())
        self.name.set("")
        self.agent.set("Any agent")
        self.tags.set("")
        self.description.set("")
        self.scope_local.set(False)
        self.prompt_text.delete("1.0", "end")
        self.rendered.delete("1.0", "end")
        self.command_text.delete("1.0", "end")
        self.name_entry.focus_set()

    def _form_prompt(self) -> AgentPrompt:
        agent = self.agent.get().strip().casefold()
        reverse = {label.casefold(): key for key, label in AGENT_LABELS.items()}
        agent_key = reverse.get(agent, "generic")
        return AgentPrompt(
            name=self.name.get(),
            prompt=self.prompt_text.get("1.0", "end").strip(),
            agent=agent_key,
            scope=self.repo if self.scope_local.get() else "",
            tags=tuple(part.strip() for part in self.tags.get().split(",") if part.strip()),
            description=self.description.get(),
        )

    def _save(self) -> None:
        try:
            prompt = self.service.validate(self._form_prompt())
            self.service.upsert(prompt)
        except (ValueError, OSError) as exc:
            messagebox.showerror("Agent prompts", str(exc), parent=self)
            return
        self._refresh_list()
        self.list_tree.selection_set(self._key(prompt))
        self.status.set(f"Saved '{prompt.name}' locally")
        self.app.set_status(f"Agent prompt saved: {prompt.name}")

    def _delete(self) -> None:
        prompt = self._current_prompt()
        if prompt is None:
            messagebox.showinfo("Agent prompts", "Choose a prompt first.", parent=self)
            return
        if not messagebox.askyesno(
            "Delete prompt", f"Delete '{prompt.name}' from this machine?", parent=self
        ):
            return
        try:
            self.service.remove(prompt.name, prompt.scope)
        except OSError as exc:
            messagebox.showerror("Agent prompts", str(exc), parent=self)
            return
        self._new()
        self._refresh_list()
        self.app.set_status(f"Agent prompt deleted: {prompt.name}")

    # ------------------------------------------------------------ preview/share
    def _rendered_texts(self) -> tuple[str, str]:
        prompt = self._form_prompt()
        rendered = self.service.render(
            prompt,
            repo=self.repo,
            branch=self._branch(),
            task=self.context_task.get().strip(),
        )
        command = self.service.command_for(prompt, rendered)
        text = " ".join(command) if command else "No suggested command for this agent"
        return rendered, text

    def _branch(self) -> str:
        for item in self.app.repositories:
            if str(item.path) == self.repo:
                return item.branch or ""
        return ""

    def _preview(self) -> None:
        rendered, command = self._rendered_texts()
        self.rendered.delete("1.0", "end")
        self.rendered.insert("1.0", rendered)
        self.command_text.delete("1.0", "end")
        self.command_text.insert("1.0", command)

    def _copy(self, text: str, label: str) -> None:
        try:
            self.clipboard_clear()
            self.clipboard_append(text)
            self.update()
        except tk.TclError as exc:
            messagebox.showerror("Agent prompts", f"Clipboard unavailable: {exc}", parent=self)
            return
        self.status.set(f"{label} copied to clipboard")
        self.app.set_status(f"{label} copied to clipboard")

    def _copy_prompt(self) -> None:
        self._copy(self._rendered_texts()[0], "Rendered prompt")

    def _copy_command(self) -> None:
        rendered, command = self._rendered_texts()
        if command.startswith("No suggested command"):
            messagebox.showinfo("Agent prompts", command, parent=self)
            return
        self._copy(command, "Suggested command")

    def _export(self) -> None:
        target = filedialog.asksaveasfilename(
            parent=self,
            title="Export agent prompts",
            defaultextension=".json",
            initialfile="agent-prompts.json",
            filetypes=[("JSON", "*.json"), ("All files", "*.*")],
        )
        if not target:
            return
        try:
            self.service.export_to(target)
        except HANDLED_EXCEPTIONS as exc:
            messagebox.showerror("Agent prompts", str(exc), parent=self)
            return
        self.app.set_status(f"Agent prompts exported to {target}")

    def _import(self) -> None:
        source = filedialog.askopenfilename(
            parent=self,
            title="Import agent prompts",
            filetypes=[("JSON", "*.json"), ("All files", "*.*")],
        )
        if not source:
            return
        try:
            prompts = self.service.import_from(source)
        except (ValueError, OSError) as exc:
            messagebox.showerror("Agent prompts", str(exc), parent=self)
            return
        self._refresh_list()
        self.status.set(f"Merged {len(prompts)} prompt(s) from {Path(source).name}")
        self.app.set_status(f"Imported {len(prompts)} agent prompt(s)")


__all__ = ["AgentPromptLibraryCenter"]
