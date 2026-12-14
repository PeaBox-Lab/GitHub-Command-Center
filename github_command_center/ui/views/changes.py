"""Changes view: the guided stage -> review -> commit workflow."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from ..styles import FONT_MONO, ui_font
from .base import BaseView, FlowRow, action_button, card, empty_state, git_status_label, git_status_tone, scrollable_text, set_initial_sash, tree


class ChangesView(BaseView):
    def build(self):
        self.root = tk.Frame(self.parent, bg=self.colors["page"])
        self.root.pack(fill="both", expand=True)
        self._message = ""
        self._selected_paths: list[str] = []
        self._preview_text = ""
        self._render()
        return self

    def refresh(self):
        # Git commands refresh every loaded view asynchronously. Keep what the
        # user typed or selected so staging a file never wipes a commit
        # message or the diff they were reading.
        if hasattr(self, "message"):
            self._message = self.message.get("1.0", "end-1c")
        if hasattr(self, "files"):
            self._selected_paths = self._paths()
        if hasattr(self, "preview"):
            self._preview_text = self.preview.get("1.0", "end-1c")

        # The shell marks the exact command that just finished, so a later
        # discovery refresh cannot clear a message typed after the commit.
        commit_ok = getattr(self.app, "_git_completion_for_refresh", None) == ("commit", "-m")
        if commit_ok:
            self._message = ""
        for child in self.root.winfo_children():
            child.destroy()
        self._render()

        if hasattr(self, "message") and self._message and not commit_ok:
            self.message.insert("1.0", self._message)
        if hasattr(self, "files"):
            for item in self.files.get_children():
                if self.files.item(item, "values")[1] in self._selected_paths:
                    self.files.selection_add(item)
            if self.files.selection():
                self.files.see(self.files.selection()[0])
                self._preview()
        elif hasattr(self, "preview") and self._preview_text:
            self.preview.delete("1.0", "end")
            self.preview.insert("1.0", self._preview_text)

    def _paths(self) -> list[str]:
        if not hasattr(self, "files"):
            return []
        return [
            self.files.item(item, "values")[1]
            for item in self.files.selection()
            if self.files.item(item, "values")[0] != "Clean"
        ]

    def _render(self):
        repo = self.app.current_repo()
        if repo is None:
            empty_state(
                self.root,
                "No repository selected",
                "Choose a repository to review and commit changes.",
                action="Choose repository",
                command=self.app.choose_repo,
            ).pack(fill="both", expand=True)
            return

        body = ttk.Panedwindow(self.root, orient="horizontal")
        left = tk.Frame(body, bg=self.colors["card"], highlightbackground=self.colors["border"], highlightthickness=1)
        right = tk.Frame(body, bg=self.colors["card"], highlightbackground=self.colors["border"], highlightthickness=1)
        body.add(left, weight=3)
        body.add(right, weight=2)

        tk.Label(left, text="Working tree", bg=self.colors["card"], fg=self.colors["text"], font=ui_font(12, semibold=True)).pack(anchor="w", padx=12, pady=(10, 4))
        # Actions sit above the tree so they stay reachable when the pane
        # is short; the tree itself expands into the remaining space.
        filebar = FlowRow(left)
        filebar.pack(fill="x", padx=8, pady=(0, 8))
        filebar.add(action_button(filebar, "Stage", self.stage, primary=True))
        filebar.add(action_button(filebar, "Unstage", self.unstage))
        filebar.add(action_button(filebar, "Discard", self.discard, danger=True))
        filebar.add(action_button(filebar, "Clean", self.clean))

        self.files = tree(
            left,
            ("state", "file"),
            {"state": "State", "file": "File"},
            {"state": 180, "file": 220},
            height=3,
        )
        self.files.tag_configure("staged", foreground=self.colors["success"])
        self.files.tag_configure("worktree", foreground=self.colors["text"])
        self.files.tag_configure("danger", foreground=self.colors["error"])
        self.files.tag_configure("conflict", foreground=self.colors["warning"])
        self.files.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.files.bind("<<TreeviewSelect>>", lambda _e: self._preview())
        self.files.bind("<Double-1>", lambda _e: self._preview())

        tk.Label(right, text="Diff preview", bg=self.colors["card"], fg=self.colors["text"], font=ui_font(12, semibold=True)).pack(anchor="w", padx=12, pady=(10, 4))
        preview_frame, self.preview = scrollable_text(right, wrap="none", height=6, font=(FONT_MONO, 9), bg=self.colors["code_bg"], fg=self.colors["code_fg"], insertbackground="white", bd=0)
        preview_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.preview.insert("1.0", "Select one or more files to see their diff.")

        # Composer pinned at the bottom: pack it first (side=bottom) so
        # the packer reserves its height before the expanding panes.
        composer = card(self.root, "Commit", "Describe the change once, then stage only what belongs to it.")
        composer.pack(side="bottom", fill="x", pady=(10, 0))
        self.message = tk.Text(composer, height=2, font=ui_font(10), wrap="word", undo=True)
        self.message.pack(fill="x", padx=14, pady=(4, 8))
        buttons = tk.Frame(composer, bg=self.colors["card"])
        buttons.pack(fill="x", padx=10, pady=(0, 12))
        action_button(buttons, "Stage all", lambda: self.app.run_git("add", "--all")).pack(side="left", padx=3)
        action_button(buttons, "Unstage all", lambda: self.app.run_git("restore", "--staged", "--")).pack(side="left", padx=3)
        action_button(buttons, "Visual diff", lambda: self.app.launch("visual-diff")).pack(side="left", padx=3)
        action_button(buttons, "Clear message", self.clear_message).pack(side="left", padx=3)
        action_button(buttons, "Commit", self.commit, primary=True).pack(side="right", padx=3)
        body.pack(fill="both", expand=True)
        set_initial_sash(body, 0.55)

        status = self.safe("status", "--porcelain=v1")
        self.files.delete(*self.files.get_children())
        lines = [value for value in status.splitlines() if value.strip()]
        if not lines:
            self.files.insert("", "end", iid="clean", values=("Clean", "Working tree is clean — nothing to stage"))
        for index, line in enumerate(lines):
            code, path = line[:2], line[3:]
            self.files.insert(
                "",
                "end",
                iid=str(index),
                values=(git_status_label(code), path),
                tags=(git_status_tone(code),),
            )

    def _preview(self):
        paths = self._paths()
        if not paths or self.app.repo is None:
            return
        sections = []
        for path in paths:
            staged = self.safe("diff", "--cached", "--", path).strip()
            unstaged = self.safe("diff", "--", path).strip()
            parts = []
            if staged:
                parts.append(f"STAGED (will be committed)\n{staged}")
            if unstaged:
                parts.append(f"WORKTREE (not staged)\n{unstaged}")
            body = "\n\n".join(parts) or "(no textual diff — binary or new file)"
            sections.append(f"── {path} ──\n{body}")
        self._preview_text = "\n\n".join(sections)
        self.preview.delete("1.0", "end")
        self.preview.insert("1.0", self._preview_text)

    def clear_message(self):
        self.message.delete("1.0", "end")
        self._message = ""

    def stage(self):
        paths = self._paths()
        if paths:
            self.app.run_git("add", "--", *paths)

    def unstage(self):
        paths = self._paths()
        if paths:
            self.app.run_git("restore", "--staged", "--", *paths)

    def commit(self):
        message = self.message.get("1.0", "end").strip()
        if not message:
            messagebox.showwarning("Commit", "Write a commit message first.", parent=self.root)
            return
        staged = self.safe("diff", "--cached", "--name-only").strip()
        if not staged:
            messagebox.showinfo(
                "Nothing staged",
                "No files are staged yet. Select files and choose Stage selected, or use Stage all.",
                parent=self.root,
            )
            return
        self.app.run_git("commit", "-m", message)

    def discard(self):
        paths = self._paths()
        if not paths:
            return
        states = {
            self.files.item(item, "values")[1]: str(self.files.item(item, "values")[0])
            for item in self.files.selection()
        }
        untracked = [path for path in paths if "Untracked" in states.get(path, "")]
        tracked = [path for path in paths if path not in untracked]
        detail = "Permanently discard the selected changes?\n\nThis cannot be undone by Git."
        if untracked:
            detail += f"\n\nUntracked files will be deleted: {', '.join(untracked)}"
        if not messagebox.askyesno("Discard changes", detail, parent=self.root):
            return
        if tracked:
            self.app.run_git("restore", "--", *tracked)
        if untracked:
            self.app.run_git("clean", "-fd", "--", *untracked)

    def clean(self):
        preview = self.safe("clean", "-nd")
        if not preview.strip():
            messagebox.showinfo("Clean", "Nothing to clean.", parent=self.root)
            return
        if messagebox.askyesno("Clean", f"{preview}\n\nDelete these untracked items permanently?", parent=self.root):
            self.app.run_git("clean", "-fd")


def build(app, parent):
    return ChangesView(app, parent).build()
