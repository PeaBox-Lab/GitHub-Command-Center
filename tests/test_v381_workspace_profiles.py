"""Workspace profile persistence and safe import behavior."""

from __future__ import annotations

import json
from pathlib import Path

from github_command_center import __version__
from github_command_center.services.workspace_profile_service import (
    WorkspaceProfile,
    WorkspaceProfileService,
    normalize_repository_path,
)


def test_workspace_profile_crud(tmp_path):
    service = WorkspaceProfileService(tmp_path)
    profile = WorkspaceProfile("Banking", "/repo", "main", "daily")
    service.upsert(profile)
    assert service.load() == [profile]
    service.upsert(WorkspaceProfile("Banking", "/repo2", "dev", "updated"))
    rows = service.load()
    assert len(rows) == 1 and rows[0].repository == "/repo2"
    service.remove("banking")
    assert service.load() == []


def test_workspace_profiles_sorted(tmp_path):
    service = WorkspaceProfileService(tmp_path)
    service.upsert(WorkspaceProfile("Zulu", "/z"))
    service.upsert(WorkspaceProfile("alpha", "/a"))
    assert [profile.name for profile in service.load()] == ["alpha", "Zulu"]


def test_workspace_import_export(tmp_path):
    service = WorkspaceProfileService(tmp_path / "one")
    service.upsert(WorkspaceProfile("A", "/a", "main", "x"))
    target = tmp_path / "profiles.json"
    service.export_to(target)
    restored = WorkspaceProfileService(tmp_path / "two")
    rows = restored.import_from(target)
    assert rows[0].name == "A" and restored.load()[0].branch == "main"


def test_malformed_storage_is_safe(tmp_path):
    service = WorkspaceProfileService(tmp_path)
    tmp_path.mkdir(exist_ok=True)
    service.path.write_text("{broken", encoding="utf-8")
    assert service.load() == []


def test_workspace_import_merges_without_deleting_local_profiles(tmp_path):
    service = WorkspaceProfileService(tmp_path / "local")
    service.upsert(WorkspaceProfile("Keep", "/keep", "main", "local"))
    service.upsert(WorkspaceProfile("Shared", "/old", "main", "old"))
    source = tmp_path / "incoming.json"
    source.write_text(
        json.dumps(
            [
                {
                    "name": "Shared",
                    "repository": "/new",
                    "branch": "dev",
                    "note": "imported",
                },
                {"name": "Added", "repository": "/added"},
            ]
        ),
        encoding="utf-8",
    )

    rows = service.import_from(source)

    assert [profile.name for profile in rows] == ["Added", "Keep", "Shared"]
    assert next(profile for profile in rows if profile.name == "Shared").repository == "/new"
    assert next(profile for profile in rows if profile.name == "Keep").repository == "/keep"


def test_workspace_import_replace_is_explicit(tmp_path):
    service = WorkspaceProfileService(tmp_path / "local")
    service.upsert(WorkspaceProfile("Keep", "/keep"))
    source = tmp_path / "incoming.json"
    source.write_text(json.dumps([{"name": "Only", "repository": "/only"}]), encoding="utf-8")

    rows = service.import_from(source, replace=True)

    assert [profile.name for profile in rows] == ["Only"]
    assert service.load() == rows


def test_repository_path_normalization_is_case_and_dots_safe(tmp_path):
    repo = tmp_path / "Repo"
    variant = str(repo) + "/."
    assert normalize_repository_path(variant) == normalize_repository_path(repo)


def test_version_v381():
    root = Path(__file__).parents[1]
    assert f'__version__ = "{__version__}"' in (
        root / "github_command_center/__init__.py"
    ).read_text(encoding="utf-8")
