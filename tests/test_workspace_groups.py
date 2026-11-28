"""Named workspace groups: portable definitions and local-only UI wiring."""

from __future__ import annotations

import json
import subprocess
import time

import pytest

from github_command_center.services.workspace_discovery import find_git_repos
from github_command_center.services.workspace_groups_service import (
    WorkspaceGroup,
    WorkspaceGroupService,
)



def _make_repo(parent, name):
    repo = parent / name
    repo.mkdir(parents=True, exist_ok=True)
    for args in (
        ["git", "init", "-q", "-b", "main"],
        ["git", "config", "user.name", "Test"],
        ["git", "config", "user.email", "test@example.com"],
    ):
        subprocess.run(args, cwd=repo, check=True, capture_output=True)
    (repo / "README.md").write_text("hello\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=repo, check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "-qm", "initial"], cwd=repo, check=True, capture_output=True
    )
    return repo


def test_validation_deduplicates_paths_and_tags(tmp_path):
    service = WorkspaceGroupService(tmp_path / "groups.json")
    group = service.validate(
        WorkspaceGroup(
            "  Client  ",
            roots=(str(tmp_path / "one"), str(tmp_path / "one"), ""),
            repositories=(str(tmp_path / "two"),),
            tags=("client", "CLIENT", "api", ""),
            note="  release work  ",
        )
    )

    assert group.name == "Client"
    assert group.roots == (str(tmp_path / "one"),)
    assert group.repositories == (str(tmp_path / "two"),)
    assert group.tags == ("client", "api")
    assert group.note == "release work"
    assert group.paths == (str(tmp_path / "one"), str(tmp_path / "two"))
    with pytest.raises(ValueError):
        service.validate(WorkspaceGroup(" ", roots=(str(tmp_path),)))


def test_export_is_relative_and_discovers_nested_repositories(tmp_path):
    workspace = tmp_path / "workspace"
    repo = _make_repo(workspace / "services", "api")
    service = WorkspaceGroupService(tmp_path / "config" / "groups.json")
    service.upsert(
        WorkspaceGroup(
            "Client",
            roots=(str(workspace),),
            tags=("client", "nested"),
            note="all client projects",
        )
    )

    tracked_file = workspace / ".gccc-workspace-groups.json"
    service.export_to(tracked_file)
    document = json.loads(tracked_file.read_text(encoding="utf-8"))
    assert document["schema_version"] == 1
    assert document["groups"][0]["roots"] == ["."]

    restored = WorkspaceGroupService(tracked_file).load()
    assert restored[0].roots == (str(workspace.resolve()),)
    assert restored[0].tags == ("client", "nested")
    assert [path.resolve() for path in find_git_repos(restored[0].paths)] == [
        repo.resolve()
    ]


def test_import_merges_groups_without_deleting_local_groups(tmp_path):
    local = WorkspaceGroupService(tmp_path / "local.json")
    local.upsert(WorkspaceGroup("Client", roots=(str(tmp_path / "old"),)))
    local.upsert(WorkspaceGroup("Personal", roots=(str(tmp_path / "personal"),)))

    shared = WorkspaceGroupService(tmp_path / "shared" / "groups.json")
    shared.upsert(
        WorkspaceGroup("Client", roots=(str(tmp_path / "new"),), tags=("shared",))
    )
    shared.upsert(WorkspaceGroup("Training", roots=(str(tmp_path / "training"),)))
    tracked = tmp_path / "shared" / ".gccc-workspace-groups.json"
    shared.export_to(tracked)

    names = [group.name for group in local.import_from(tracked)]

    assert names == ["Client", "Personal", "Training"]
    by_name = {group.name: group for group in local.load()}
    assert by_name["Client"].roots == (str((tmp_path / "new").resolve()),)
    assert by_name["Client"].tags == ("shared",)
    assert by_name["Personal"].roots == (str(tmp_path / "personal"),)


def test_malformed_files_are_safe(tmp_path):
    path = tmp_path / "groups.json"
    path.write_text("not json", encoding="utf-8")
    service = WorkspaceGroupService(path)
    assert service.load() == []
    with pytest.raises(ValueError):
        service.import_from(path)

    path.write_text(json.dumps({"groups": [{"name": ""}, "bad"]}), encoding="utf-8")
    assert service.load() == []
    with pytest.raises(ValueError):
        service.import_from(path)


def test_command_registry_exposes_workspace_groups():
    from github_command_center.ui.command_registry import get

    command = get("workspace-groups")
    assert command is not None
    assert command.label == "Workspace groups"
    assert command.capability == "none"
    assert command.resolve().__name__ == "WorkspaceGroupsCenter"


def test_workspace_groups_center_saves_and_applies_a_group(tmp_path, monkeypatch):
    tk = pytest.importorskip("tkinter")
    from github_command_center.centers.workspace_groups import WorkspaceGroupsCenter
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
    center = WorkspaceGroupsCenter(app)
    try:
        workspace = tmp_path / "workspace"
        repo = _make_repo(workspace, "demo")
        center.name.set("Client")
        center.roots.set(str(workspace))
        center.repositories.set(str(repo))
        center.tags.set("client, api")
        center.save_group()

        assert [group.name for group in center.service.load()] == ["Client"]
        assert center.service.load()[0].tags == ("client", "api")
        center.refresh()
        center.tree.selection_set("0")
        center.use_selected()

        assert app.prefs["workspace_roots"] == [str(workspace)]
        assert app.prefs["onboarding_complete"] is True
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline and not app.repositories:
            app.update()
            time.sleep(0.02)
        assert any(item.path == repo.resolve() for item in app.repositories)
    finally:
        center.destroy()
        app.destroy()


def test_remove_is_case_insensitive_and_preserves_other_groups(tmp_path):
    service = WorkspaceGroupService(tmp_path / "groups.json")
    service.upsert(WorkspaceGroup("Client", roots=(str(tmp_path / "client"),)))
    service.upsert(WorkspaceGroup("Personal", roots=(str(tmp_path / "personal"),)))

    remaining = [group.name for group in service.remove("client")]

    assert remaining == ["Personal"]
