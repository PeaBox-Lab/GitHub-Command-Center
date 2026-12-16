"""Task workspaces: safe worktree plans and generated editor files."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest

from github_command_center.services.task_workspace_service import (
    TaskWorkspaceService,
    slugify,
    valid_branch,
)

from .git_fixture import GitFixture


def _git_repo(path, name, message="initial"):
    path.mkdir(parents=True, exist_ok=True)
    for args in (
        ["git", "init", "-q", "-b", "main"],
        ["git", "config", "user.name", "Test"],
        ["git", "config", "user.email", "test@example.com"],
    ):
        subprocess.run(args, cwd=path, check=True, capture_output=True)
    (path / "README.md").write_text(name + "\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-qm", message], cwd=path, check=True, capture_output=True)
    return path


def _git_text(path, *args):
    return subprocess.run(
        ["git", "-C", str(path), *args], text=True, capture_output=True, check=True
    ).stdout.strip()


def _service() -> TaskWorkspaceService:
    return TaskWorkspaceService(max_workers=1)


def test_slug_and_branch_validation_reject_option_injection():
    assert slugify("  Auth / Flow!  ") == "auth-flow"
    assert valid_branch("task/auth-flow")
    assert not valid_branch("--force")
    assert not valid_branch("bad..name")
    assert not valid_branch("bad name")


def test_plan_is_dry_run_and_uses_nested_task_directory(tmp_path):
    fixture = GitFixture()
    try:
        fixture.write("README.md", "hello")
        fixture.commit()
        parent = tmp_path / "tasks"
        parent.mkdir()

        plan = _service().plan([fixture.path], "Auth Flow", str(parent))

        assert plan.slug == "auth-flow"
        assert plan.base == "HEAD"
        assert plan.branch_prefix == "task"
        assert len(plan.repositories) == 1
        item = plan.repositories[0]
        assert item.action == "planned"
        assert item.branch == "task/auth-flow"
        safe_name = re.sub(r"[^A-Za-z0-9._-]+", "-", fixture.path.name).strip("-._") or "repo-0"
        assert item.target == str(parent / "auth-flow" / safe_name)
        assert not (parent / "auth-flow").exists()
        assert plan.workspace_file == str(parent / "auth-flow" / "auth-flow.code-workspace")
    finally:
        fixture.close()


def test_plan_skips_dirty_and_divergent_sources(tmp_path):
    dirty = GitFixture()
    divergent = GitFixture()
    try:
        dirty.write("README.md", "hello")
        dirty.commit()
        dirty.write("draft.txt", "uncommitted")

        divergent.write("README.md", "hello")
        divergent.commit()
        divergent.run("checkout", "-qb", "feature")
        divergent.write("feature.txt", "feature")
        divergent.commit("feature")
        divergent.run("branch", "--set-upstream-to=main", "feature")
        divergent.run("checkout", "-q", "main")
        divergent.write("main.txt", "main")
        divergent.commit("main")
        divergent.run("checkout", "-q", "feature")

        plan = _service().plan([dirty.path, divergent.path], "Focus", str(tmp_path))
        reasons = {item.name: item.reason for item in plan.repositories}

        assert all(item.action == "skipped" for item in plan.repositories)
        assert "uncommitted" in reasons[dirty.path.name]
        assert "divergent" in reasons[divergent.path.name]
    finally:
        dirty.close()
        divergent.close()


def test_plan_skips_existing_branch_and_existing_target(tmp_path):
    branch_repo = _git_repo(tmp_path / "one" / "demo", "demo")
    target_repo = _git_repo(tmp_path / "two" / "other", "other")
    _git_text(branch_repo, "branch", "task/existing")

    parent = tmp_path / "tasks"
    parent.mkdir()
    (parent / "existing" / "other").mkdir(parents=True)

    plan = _service().plan([branch_repo, target_repo], "existing", str(parent))
    reasons = {item.name: item.reason for item in plan.repositories}

    assert reasons["demo"] == "Branch 'task/existing' already exists"
    assert reasons["other"] == "Task worktree path already exists"


def test_create_makes_worktrees_and_a_relative_code_workspace(tmp_path):
    fixture = GitFixture()
    try:
        fixture.write("README.md", "hello")
        fixture.commit()
        parent = tmp_path / "tasks"
        parent.mkdir()
        service = _service()
        plan = service.plan([fixture.path], "Auth Flow", str(parent))

        report = service.create(plan)

        assert report.dry_run is False
        assert report.summary == {"total": 1, "created": 1, "skipped": 0, "error": 0}
        item = report.results[0]
        assert item.action == "created"
        assert (Path(item.target) / ".git").exists()
        assert _git_text(item.target, "branch", "--show-current") == "task/auth-flow"
        assert report.workspace_file == plan.workspace_file
        document = json.loads(Path(plan.workspace_file).read_text(encoding="utf-8"))
        # Folder names are sanitized (trailing punctuation stripped), so
        # assert the actual created worktree folder, not the raw repo name.
        assert document["folders"] == [{"path": Path(item.target).name}]
        assert document["settings"] == {}
        assert json.loads(report.to_json())["summary"]["created"] == 1
    finally:
        fixture.close()


def test_create_writes_only_successful_worktrees(tmp_path):
    clean = _git_repo(tmp_path / "repos" / "clean", "clean")
    dirty = _git_repo(tmp_path / "repos" / "dirty", "dirty")
    (dirty / "draft.txt").write_text("uncommitted", encoding="utf-8")
    parent = tmp_path / "tasks"
    parent.mkdir()
    service = _service()

    plan = service.plan([clean, dirty], "Mixed", str(parent))
    report = service.create(plan)

    assert [item.action for item in report.results] == ["created", "skipped"]
    document = json.loads(Path(report.workspace_file).read_text(encoding="utf-8"))
    assert document["folders"] == [{"path": "clean"}]


def test_duplicate_repository_names_get_unique_targets(tmp_path):
    first = _git_repo(tmp_path / "one" / "same", "same")
    second = _git_repo(tmp_path / "two" / "same", "same")
    parent = tmp_path / "tasks"
    parent.mkdir()

    plan = _service().plan([first, second], "Docs", str(parent))
    targets = [item.target for item in plan.repositories]

    assert [Path(path).name for path in targets] == ["same", "same-2"]


def test_invalid_settings_are_rejected_before_git_runs(tmp_path, monkeypatch):
    import github_command_center.services.task_workspace_service as module

    def unexpected(*args, **kwargs):
        raise AssertionError("invalid settings must not run Git")

    monkeypatch.setattr(module, "inspect_repo", unexpected)
    repo = _git_repo(tmp_path / "repo", "repo")
    service = TaskWorkspaceService()

    with pytest.raises(ValueError):
        service.plan([repo], "---", str(tmp_path))
    with pytest.raises(ValueError):
        service.plan([repo], "Task", str(tmp_path / "missing"))
    with pytest.raises(ValueError):
        service.plan([repo], "Task", str(tmp_path), branch_prefix="--bad")
    with pytest.raises(ValueError):
        service.plan([repo], "Task", str(tmp_path), base="--upload-pack=evil")
