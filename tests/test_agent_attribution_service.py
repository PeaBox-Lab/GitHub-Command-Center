"""Agent attribution reads local trailers without a forge or network call."""

from __future__ import annotations

import json

from github_command_center.services.agent_attribution_service import (
    AgentAttributionService,
    agent_label,
)

from .git_fixture import GitFixture


def _commit_with_trailer(fixture, message: str, trailer: str) -> None:
    fixture.write("notes.txt", message + "\n")
    fixture.run("add", ".")
    fixture.run("commit", "-q", "-m", message, "-m", trailer)


def test_agent_label_normalizes_known_and_unknown_identities():
    assert agent_label("Claude <noreply@anthropic.com>") == "Claude Code"
    assert agent_label("GitHub Copilot <copilot@github.com>") == "Copilot"
    assert agent_label('"Devin" <devin@example.com>') == "Devin"
    assert agent_label("Jane Doe <jane@example.com>") == "Jane Doe"


def test_analyze_detects_trailers_and_bot_authors():
    fixture = GitFixture()
    try:
        fixture.write("README.md", "hello")
        fixture.commit("human setup")
        _commit_with_trailer(fixture, "agent feature", "Co-authored-by: Claude <noreply@anthropic.com>")
        _commit_with_trailer(fixture, "review fix", "Generated-by: GitHub Copilot <bot@github.com>")

        report = AgentAttributionService(max_workers=1).analyze(fixture.path, "demo")

        assert report.error == ""
        assert report.total_commits == 3
        assert report.agent_commits == 2
        assert report.percent == 66.7
        assert report.agents == ["Claude Code", "Copilot"]
        assert report.files_touched == 1
        assert report.last_agent_commit
        assert any("Claude Code" in item for item in report.samples)
        assert "67%" in report.summary
        assert json.loads(
            json.dumps({"agents": report.agents, "total": report.total_commits})
        )["total"] == 3
    finally:
        fixture.close()


def test_analyze_counts_bot_author_without_trailer():
    fixture = GitFixture()
    try:
        fixture.write("README.md", "hello")
        fixture.commit("initial")
        fixture.write("deps.txt", "update")
        fixture.run("add", ".")
        fixture.run(
            "-c", "user.name=dependabot[bot]",
            "-c", "user.email=49699333+dependabot[bot]@users.noreply.github.com",
            "commit", "-q", "-m", "Bump requests",
        )

        report = AgentAttributionService(max_workers=1).analyze(fixture.path)

        assert report.agent_commits == 1
        assert report.agents == ["Dependabot"]
    finally:
        fixture.close()


def test_analyze_handles_empty_and_missing_repositories(tmp_path):
    missing = AgentAttributionService().analyze(tmp_path / "missing")
    assert missing.error == "Repository folder is unavailable"
    assert missing.summary == missing.error

    empty = tmp_path / "empty"
    empty.mkdir()
    report = AgentAttributionService().analyze(empty)
    assert report.error == "Not a Git worktree"
    assert report.summary == report.error


def test_analyze_all_combines_repositories_and_sorts_by_share():
    first = GitFixture()
    second = GitFixture()
    try:
        first.write("README.md", "one")
        first.commit("initial")
        _commit_with_trailer(first, "agent work", "Generated-by: Aider <aider@example.com>")

        second.write("README.md", "two")
        second.commit("initial")
        second.write("extra.txt", "more")
        second.commit("manual work")

        reports = AgentAttributionService(max_workers=1).analyze_all([second, first])

        assert reports.total_commits == 4
        assert reports.agent_commits == 1
        assert reports.percent == 25.0
        assert reports.repositories[0].agents == ["Aider"]
        assert "1 of 4 commits agent-authored" in reports.summary
        assert json.loads(reports.to_json())["limit"] == 200
    finally:
        first.close()
        second.close()


def test_runner_failure_is_reported_without_raising(tmp_path):
    (tmp_path / ".git").mkdir()

    def broken(path, args):
        raise RuntimeError("git unavailable")

    report = AgentAttributionService(runner=broken).analyze(tmp_path)

    assert report.error == "git unavailable"
    assert report.total_commits == 0
