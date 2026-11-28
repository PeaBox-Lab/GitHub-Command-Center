"""Agent session visibility reads local logs without live process inspection."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from github_command_center.services.agent_session_service import (
    AgentSessionService,
    AgentSessionSource,
    redact,
)


def test_redact_masks_obvious_local_log_secrets():
    text = "Use token=abcdefgh123456 with ghp_abcdefghijklmnop or Bearer sk-abcdefghijklmnop"

    cleaned = redact(text)

    assert "abcdefgh123456" not in cleaned
    assert "ghp_abcdefghijklmnop" not in cleaned
    assert "sk-abcdefghijklmnop" not in cleaned
    assert "token=[redacted]" in cleaned
    assert "[redacted]" in cleaned


def test_jsonl_tail_extracts_session_context_and_repo(tmp_path):
    repo = tmp_path / "workspace" / "demo"
    repo.mkdir(parents=True)
    logs = tmp_path / "home" / ".claude" / "projects" / "demo"
    logs.mkdir(parents=True)
    log = logs / "session.jsonl"
    log.write_text(
        "\n".join(
            [
                json.dumps({"type": "session_meta", "sessionId": "abc123", "cwd": str(repo)}),
                json.dumps(
                    {
                        "type": "user",
                        "timestamp": "2026-11-28T10:00:00Z",
                        "message": {"role": "user", "content": [{"type": "text", "text": "Review auth flow"}]},
                    }
                ),
                json.dumps(
                    {
                        "type": "assistant",
                        "message": {
                            "role": "assistant",
                            "content": [{"type": "text", "text": "Set token=abcdefgh123456"}],
                        },
                    }
                ),
            ]
        ),
        encoding="utf-8",
    )
    source = AgentSessionSource("Claude Code", logs, ("**/*.jsonl",), "jsonl", 5)

    report = AgentSessionService(home=tmp_path / "home").scan_all(
        [SimpleNamespace(path=repo, name="demo")], sources=[source]
    )

    assert report.sources[0].files == 1
    assert report.sources[0].sessions == 1
    assert len(report.sessions) == 1
    session = report.sessions[0]
    assert session.agent == "Claude Code"
    assert session.session == "abc123"
    assert session.repo == "demo"
    assert session.title == "Review auth flow"
    assert session.last_activity == "2026-11-28T10:00:00Z"
    assert session.events == 3
    assert session.excerpt == "Set token=[redacted]"
    assert "demo" in session.summary
    assert json.loads(report.to_json())["sessions"][0]["session"] == "abc123"


def test_default_sources_find_codex_json_aider_text_and_custom_root(tmp_path):
    home = tmp_path / "home"
    repo = tmp_path / "workspace" / "demo"
    repo.mkdir(parents=True)
    codex = home / ".codex" / "sessions" / "2026" / "11" / "28"
    codex.mkdir(parents=True)
    (codex / "run.json").write_text(
        json.dumps(
            [
                {
                    "type": "session_meta",
                    "id": "codex-1",
                    "cwd": str(repo),
                    "timestamp": "2026-11-28T09:00:00Z",
                },
                {"type": "user_message", "message": "Polish the README", "timestamp": "2026-11-28T09:01:00Z"},
            ]
        ),
        encoding="utf-8",
    )
    (repo / ".aider.chat.history.md").write_text("user: Add tests\nassistant: tests added\n", encoding="utf-8")
    custom = tmp_path / "custom-logs"
    custom.mkdir()
    (custom / "note.log").write_text("assistant: shipped\n", encoding="utf-8")

    service = AgentSessionService(home=home, extra_roots=[custom])
    report = service.scan_all([SimpleNamespace(path=repo, name="demo")])

    by_agent = {item.agent: item for item in report.sessions}
    assert set(by_agent) == {"Codex", "Aider", "Custom: custom-logs"}
    assert by_agent["Codex"].repo == "demo"
    assert by_agent["Codex"].title == "Polish the README"
    assert by_agent["Aider"].events == 2
    assert by_agent["Custom: custom-logs"].excerpt == "assistant: shipped"
    assert not [item for item in report.sources if item.error]
    assert "3 recent session(s)" in report.summary


def test_missing_and_broken_sources_are_reported_without_failing(tmp_path, monkeypatch):
    service = AgentSessionService(home=tmp_path / "empty", extra_roots=[tmp_path / "missing"])
    empty = service.scan_all([])

    assert empty.sessions == []
    assert empty.summary == "0 recent session(s) from 5 local source(s)"
    assert not [item for item in empty.sources if item.error]

    def deny_glob(_self, _pattern):
        raise OSError("scan denied")

    monkeypatch.setattr(Path, "glob", deny_glob)
    broken = AgentSessionSource("Broken", tmp_path, patterns=("**/*.jsonl",), format="auto")
    report = service.scan_all([], sources=[broken])

    assert report.sessions == []
    assert report.sources[0].error == "scan denied"
    assert "1 source issue(s)" in report.summary


def test_extra_roots_can_be_replaced_after_startup(tmp_path):
    first = tmp_path / "first"
    second = tmp_path / "second"
    for folder, name in ((first, "one.log"), (second, "two.log")):
        folder.mkdir()
        (folder / name).write_text("assistant: done\n", encoding="utf-8")
    service = AgentSessionService(home=tmp_path / "empty", extra_roots=[first])

    service.set_extra_roots([second])
    report = service.scan_all([])

    assert len(report.sessions) == 1
    assert "second" in report.sessions[0].path
