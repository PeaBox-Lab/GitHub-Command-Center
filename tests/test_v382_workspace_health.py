from pathlib import Path

from github_command_center import __version__
from github_command_center.services.workspace_health_service import (
    WorkspaceHealth,
    WorkspaceHealthService,
    WorkspaceOpenPlan,
)
from github_command_center.services.workspace_profile_service import WorkspaceProfile


def test_missing_workspace(tmp_path):
    result = WorkspaceHealthService().inspect(
        WorkspaceProfile("Missing", str(tmp_path / "none"), "main")
    )
    assert not result.exists and result.status == "Missing"


def test_non_git_workspace(tmp_path):
    result = WorkspaceHealthService().inspect(WorkspaceProfile("Folder", str(tmp_path)))
    assert result.exists and not result.is_git_repository
    assert result.status == "Not a Git repository"


def test_open_plan_blocks_unavailable_workspaces(monkeypatch):
    service = WorkspaceHealthService()
    monkeypatch.setattr(
        service, "inspect", lambda _profile: WorkspaceHealth(False, False, False, "", "Missing")
    )
    plan = service.open_plan(WorkspaceProfile("Demo", "/missing", "main"))
    assert plan == WorkspaceOpenPlan(False, False, "Cannot open 'Demo': missing.")


def test_open_plan_requires_confirmation_for_missing_branch(monkeypatch):
    service = WorkspaceHealthService()
    monkeypatch.setattr(
        service,
        "inspect",
        lambda _profile: WorkspaceHealth(True, True, False, "main", "Branch missing"),
    )
    plan = service.open_plan(WorkspaceProfile("Demo", "/repo", "feature"))
    assert plan.allowed and not plan.switch
    assert "branch not switched" in plan.message
    assert "Branch 'feature' is missing in Demo" in plan.confirmation


def test_open_plan_switches_to_verified_branch(monkeypatch):
    service = WorkspaceHealthService()
    monkeypatch.setattr(
        service, "inspect", lambda _profile: WorkspaceHealth(True, True, True, "main", "Ready")
    )
    plan = service.open_plan(WorkspaceProfile("Demo", "/repo", "feature"))
    assert plan.allowed and plan.switch and "switching to feature" in plan.message


def test_v382_version():
    root = Path(__file__).parents[1]
    assert f'__version__ = "{__version__}"' in (
        root / "github_command_center/__init__.py"
    ).read_text()
