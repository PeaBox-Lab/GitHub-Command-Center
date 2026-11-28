"""Local agent instruction detection stays shallow, read-only and honest."""

from __future__ import annotations

import json
from types import SimpleNamespace

from github_command_center.services.agent_config_service import (
    AgentConfigService,
)


def _service() -> AgentConfigService:
    return AgentConfigService(max_workers=1)


def test_scan_detects_every_known_instruction_file(tmp_path):
    for filename in (
        "AGENTS.md",
        "CLAUDE.md",
        ".cursorrules",
        "aider.conf.yml",
        ".aider.conf.yml",
        "GEMINI.md",
        ".windsurfrules",
        ".github/copilot-instructions.md",
    ):
        target = tmp_path / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("instructions", encoding="utf-8")
    (tmp_path / ".claude" / "skills").mkdir(parents=True)
    (tmp_path / ".cursor" / "rules").mkdir(parents=True)
    (tmp_path / ".cursor" / "rules" / "main.mdc").write_text("rule", encoding="utf-8")

    report = _service().scan(tmp_path, "demo")

    assert report.enabled is True
    assert report.name == "demo"
    assert report.error == ""
    assert report.agents == [
        "Agents",
        "Aider",
        "Claude Code",
        "Copilot",
        "Cursor",
        "Gemini CLI",
        "Windsurf",
    ]
    paths = {item.path for item in report.configs}
    assert paths == {
        "AGENTS.md",
        "CLAUDE.md",
        ".claude",
        ".github/copilot-instructions.md",
        ".cursorrules",
        ".cursor/rules",
        "aider.conf.yml",
        ".aider.conf.yml",
        "GEMINI.md",
        ".windsurfrules",
    }
    claude = next(item for item in report.configs if item.path == ".claude")
    assert claude.kind == "dir"
    cursor = next(item for item in report.configs if item.path == ".cursor/rules")
    assert cursor.detail == "1 rule file"
    assert "Claude Code" in report.summary


def test_scan_without_instructions_is_not_enabled(tmp_path):
    (tmp_path / "README.md").write_text("plain repository", encoding="utf-8")

    report = _service().scan(tmp_path)

    assert report.enabled is False
    assert report.configs == []
    assert report.summary == "No agent instructions found"
    assert report.name == tmp_path.name


def test_scan_unavailable_path_reports_an_error(tmp_path):
    report = _service().scan(tmp_path / "missing")

    assert report.enabled is False
    assert report.error == "Repository folder is unavailable"
    assert report.summary == report.error


def test_scan_all_sorts_enabled_first_and_summarizes(tmp_path):
    enabled = tmp_path / "enabled"
    enabled.mkdir()
    (enabled / "AGENTS.md").write_text("go", encoding="utf-8")
    other = tmp_path / "other"
    other.mkdir()
    (other / ".cursorrules").write_text("rule", encoding="utf-8")
    plain = tmp_path / "plain"
    plain.mkdir()
    repos = [
        SimpleNamespace(path=plain, name="plain"),
        SimpleNamespace(path=other, name="other"),
        SimpleNamespace(path=enabled, name="enabled"),
    ]

    report = _service().scan_all(repos)

    assert [item.name for item in report.repositories] == ["enabled", "other", "plain"]
    assert report.enabled_count == 2
    assert report.summary == (
        "2 of 3 repositories agent-enabled (Agents 1, Cursor 1)"
    )
    assert json.loads(report.to_json())["repositories"][0]["name"] == "enabled"


def test_scan_all_accepts_plain_paths_and_empty_input(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "CLAUDE.md").write_text("memory", encoding="utf-8")

    report = _service().scan_all([repo])

    assert report.enabled_count == 1
    assert report.repositories[0].name == "repo"
    assert _service().scan_all([]).summary == "0 of 0 repositories agent-enabled"
