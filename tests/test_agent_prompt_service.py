"""Local prompt recipes stay non-secret, mergeable and preview-only."""

from __future__ import annotations

import json

import pytest

from github_command_center.services.agent_prompt_service import (
    AgentPrompt,
    AgentPromptService,
)


def _service(tmp_path) -> AgentPromptService:
    return AgentPromptService(tmp_path / "prompts.json")


def _prompt(**kwargs) -> AgentPrompt:
    values = {
        "name": "Review changes",
        "prompt": "Review {{repo}} on {{branch}} for {{task}}",
        "agent": "claude",
        "description": "Focused review",
        "tags": ("review", "quality"),
    }
    values.update(kwargs)
    return AgentPrompt(**values)


def test_validate_rejects_empty_names_bodies_and_unknown_agents():
    with pytest.raises(ValueError, match="name is required"):
        AgentPromptService.validate(_prompt(name="  "))
    with pytest.raises(ValueError, match="body is required"):
        AgentPromptService.validate(_prompt(prompt="   "))
    with pytest.raises(ValueError, match="Unsupported agent"):
        AgentPromptService.validate(_prompt(agent="unknown"))


def test_save_load_upsert_and_remove_use_atomic_json(tmp_path):
    service = _service(tmp_path)
    repo = tmp_path / "project"
    repo.mkdir()

    service.upsert(_prompt(scope=str(repo)))
    service.upsert(_prompt(name="Summarise", agent="generic", scope="", tags=("notes", "notes")))

    prompts = service.load()
    assert [item.name for item in prompts] == ["Summarise", "Review changes"]
    assert prompts[1].scope == str(repo)
    assert prompts[0].tags == ("notes",)
    assert json.loads(service.path.read_text(encoding="utf-8"))["version"] == 1
    assert not (tmp_path / "prompts.json.tmp").exists()

    service.remove("Review changes", str(repo))
    assert [item.name for item in service.load()] == ["Summarise"]


def test_for_scope_includes_global_prompts_once(tmp_path):
    service = _service(tmp_path)
    first = tmp_path / "one"
    second = tmp_path / "two"
    first.mkdir()
    second.mkdir()
    service.upsert(_prompt(name="Global", scope=""))
    service.upsert(_prompt(name="One only", scope=str(first)))
    service.upsert(_prompt(name="Two only", scope=str(second)))

    assert [item.name for item in service.for_scope(str(first))] == ["Global", "One only"]
    assert [item.name for item in service.for_scope(str(second))] == ["Global", "Two only"]
    assert [item.name for item in service.for_scope("")] == ["Global"]


def test_render_and_command_preview_are_argv_only(tmp_path):
    prompt = _prompt()
    rendered = AgentPromptService.render(
        prompt, repo=str(tmp_path / "demo"), branch="feature", task="Auth flow"
    )

    assert rendered == f"Review {tmp_path / 'demo'} on feature for Auth flow"
    assert AgentPromptService.command_for(prompt, rendered) == (
        "claude", "-p", rendered
    )
    assert AgentPromptService.command_for(_prompt(agent="generic"), rendered) == ()


def test_import_merges_by_name_and_scope(tmp_path):
    service = _service(tmp_path)
    repo = tmp_path / "repo"
    repo.mkdir()
    service.upsert(_prompt(name="Keep me", scope=str(repo)))
    service.upsert(_prompt(name="Replace me", prompt="old text"))

    source = tmp_path / "shared.json"
    source.write_text(
        json.dumps(
            {
                "version": 1,
                "prompts": [
                    {
                        "name": "Replace me",
                        "prompt": "new text",
                        "agent": "aider",
                        "scope": "",
                        "tags": [],
                        "description": "",
                    },
                    {
                        "name": "From a friend",
                        "prompt": "Review {{repo}}",
                        "agent": "copilot",
                        "scope": "",
                        "tags": ["shared"],
                        "description": "",
                    },
                ],
            }
        ),
        encoding="utf-8",
    )

    prompts = service.import_from(source)
    by_name = {item.name: item for item in prompts}

    assert len(prompts) == 3
    assert by_name["Keep me"].scope == str(repo)
    assert by_name["Replace me"].prompt == "new text"
    assert by_name["From a friend"].agent == "copilot"


def test_corrupt_storage_is_ignored_and_bad_import_is_rejected(tmp_path):
    service = _service(tmp_path)
    service.path.write_text("{not json", encoding="utf-8")
    assert service.load() == []

    source = tmp_path / "bad.json"
    source.write_text('{"prompts": [{"name": "X", "prompt": ""}]}', encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid prompt"):
        service.import_from(source)
