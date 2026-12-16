"""Agent prompt library window and command-registry wiring."""

from __future__ import annotations

import json
import time

import pytest

from github_command_center.services.agent_prompt_service import AgentPrompt


def _temp_app(tmp_path, monkeypatch):
    tk = pytest.importorskip("tkinter")
    from github_command_center.services.preferences_service import PreferencesService
    from github_command_center.ui import shell

    class TempPreferences(PreferencesService):
        def __init__(self):
            super().__init__(tmp_path / "prefs.json")

    monkeypatch.setattr(shell, "PreferencesService", TempPreferences)
    try:
        app = shell.CommandCenterApp(auto_onboard=False)
    except tk.TclError as exc:
        pytest.skip(f"Tk is not available: {exc}")
    app.withdraw()
    return tk, app


def _wait_for(predicate, app, seconds=5):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        app.update()
        if predicate():
            return True
        time.sleep(0.02)
    return bool(predicate())


def test_command_registry_exposes_agent_prompts():
    from github_command_center.ui.command_registry import get

    command = get("agent-prompts")
    assert command is not None
    assert command.label == "Agent prompt library"
    assert command.capability == "none"
    assert command.resolve().__name__ == "AgentPromptLibraryCenter"


def test_prompt_library_saves_previews_and_exports(tmp_path, monkeypatch):
    from github_command_center.ui.agent_prompts import AgentPromptLibraryCenter

    _tk, app = _temp_app(tmp_path, monkeypatch)
    app.repo = str(tmp_path / "demo")
    center = AgentPromptLibraryCenter(app)
    copied: list[str] = []
    try:
        center.name.set("Review")
        center.agent.set("Claude")
        center.tags.set("review, quality")
        center.prompt_text.insert("1.0", "Review {{repo}} on {{branch}} for {{task}}")
        center.context_task.set("Auth flow")

        center._save()
        assert _wait_for(lambda: len(center.prompts) == 1, app)
        assert center.prompts[0].agent == "claude"
        assert center.prompts[0].tags == ("review", "quality")

        center._preview()
        rendered = center.rendered.get("1.0", "end").strip()
        command = center.command_text.get("1.0", "end").strip()
        assert rendered == "Review " + str(tmp_path / "demo") + " on  for Auth flow"
        assert command.startswith("claude -p Review ")

        target = tmp_path / "exported.json"
        monkeypatch.setattr(
            "github_command_center.ui.agent_prompts.filedialog.asksaveasfilename",
            lambda **_kwargs: str(target),
        )
        center._export()
        document = json.loads(target.read_text(encoding="utf-8"))
        assert document["prompts"][0]["name"] == "Review"

        monkeypatch.setattr(center, "clipboard_clear", lambda: None)
        monkeypatch.setattr(center, "clipboard_append", copied.append)
        center._copy_prompt()
        assert copied and "Auth flow" in copied[0]
    finally:
        center.destroy()
        app.destroy()


def test_prompt_library_delete_requires_confirmation(tmp_path, monkeypatch):
    from github_command_center.ui.agent_prompts import AgentPromptLibraryCenter

    _tk, app = _temp_app(tmp_path, monkeypatch)
    center = AgentPromptLibraryCenter(app)
    try:
        center.service.upsert(AgentPrompt("Temp", "Do the thing"))
        center._refresh_list()
        center.list_tree.selection_set(center._key(center.prompts[0]))
        monkeypatch.setattr(
            "github_command_center.ui.agent_prompts.messagebox.askyesno",
            lambda *_args, **_kwargs: False,
        )
        center._delete()
        assert len(center.service.load()) == 1
    finally:
        center.destroy()
        app.destroy()
