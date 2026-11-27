from __future__ import annotations

from datetime import datetime, timezone

from github_command_center.services.portfolio_dashboard_service import (
    PortfolioDashboardService,
)
from github_command_center.services.workspace_profile_service import (
    WorkspaceProfile,
    WorkspaceProfileService,
)

from .git_fixture import GitFixture

def CLOCK():
    return datetime(2026, 11, 28, 12, 0, tzinfo=timezone.utc)


def _service(tmp_path, *, profiles=None):
    return PortfolioDashboardService(
        cache_path=tmp_path / "portfolio.json",
        profiles=profiles or WorkspaceProfileService(tmp_path / "config"),
        clock=CLOCK,
    )


def test_load_without_cache_stays_pending_and_local_only(tmp_path, monkeypatch):
    import github_command_center.services.portfolio_dashboard_service as module

    def unexpected(*args, **kwargs):
        raise AssertionError("startup must not discover or call a forge")

    monkeypatch.setattr(module, "discover_repositories", unexpected)

    service = _service(tmp_path)
    assert service.snapshot.items == []
    assert service.snapshot.local.status == "pending"
    assert service.snapshot.forge.status == "not_requested"
    assert service.snapshot.summary["total"] == 0


def test_refresh_local_reports_dirty_repository_without_forge_data(tmp_path):
    fixture = GitFixture()
    try:
        fixture.write("notes.txt", "draft")
        service = _service(tmp_path)

        snapshot = service.refresh_local([fixture.path])

        assert snapshot.local.status == "ok"
        assert snapshot.profiles.status == "ok"
        assert len(snapshot.items) == 1
        item = snapshot.items[0]
        assert item.key == str(fixture.path.resolve())
        assert item.origin == ["discovery"]
        assert item.local.branch == "main"
        assert item.local.changed == 1
        assert item.local.clean is False
        assert item.local.health == "Uncommitted work"
        assert item.local.ahead is None
        assert item.local.behind is None
        assert item.forge.status == "not_requested"
        assert item.forge.review_requested is None
        assert snapshot.summary["dirty"] == 1
        assert snapshot.summary["forge_incomplete"] == 1
    finally:
        fixture.close()


def test_refresh_local_merges_saved_profiles(tmp_path):
    discovered = GitFixture()
    profiled = GitFixture()
    try:
        profiles = WorkspaceProfileService(tmp_path / "config")
        profiles.upsert(
            WorkspaceProfile("Release", str(profiled.path), "main", "release work")
        )
        service = _service(tmp_path, profiles=profiles)

        snapshot = service.refresh_local([discovered.path])

        by_name = {item.name: item for item in snapshot.items}
        assert set(by_name) == {discovered.path.name, profiled.path.name}
        release = by_name[profiled.path.name]
        assert release.origin == ["profile"]
        assert release.profile_name == "Release"
        assert release.note == "release work"
        assert release.local.branch == "main"
        assert release.local.valid is True
    finally:
        discovered.close()
        profiled.close()


def test_adopt_discovered_reuses_shell_scan_results(tmp_path, monkeypatch):
    import github_command_center.services.portfolio_dashboard_service as module

    def unexpected(*args, **kwargs):
        raise AssertionError("adopt_discovered must not scan again")

    monkeypatch.setattr(module, "discover_repositories", unexpected)
    fixture = GitFixture()
    try:
        service = _service(tmp_path)
        service.adopt_discovered([module.inspect_repo(fixture.path)], [fixture.path])
        assert len(service.snapshot.items) == 1
        assert service.snapshot.local.roots == [str(fixture.path)]
        assert service.snapshot.items[0].local.branch == "main"
    finally:
        fixture.close()


def test_attach_forge_normalizes_remote_rows_and_persists(tmp_path):
    fixture = GitFixture()
    try:
        service = _service(tmp_path)
        service.refresh_local([fixture.path])

        forge = service.attach_forge(
            fixture.path,
            provider="github",
            pull_requests=[
                {
                    "number": 7,
                    "title": "Fix the thing",
                    "state": "opened",
                    "author": {"login": "dev"},
                    "url": "https://example.test/pr/7",
                    "reviewRequests": [{"login": "reviewer"}],
                },
                "not-a-dict",
            ],
            workflows=[
                {
                    "displayTitle": "CI",
                    "status": "completed",
                    "conclusion": "failure",
                    "url": "https://example.test/run/1",
                }
            ],
        )

        assert forge.status == "ok"
        assert forge.provider == "github"
        assert len(forge.pull_requests) == 1
        assert forge.pull_requests[0]["state"] == "open"
        assert forge.pull_requests[0]["author"]["login"] == "dev"
        assert forge.review_requested == 1
        assert forge.ci_status == "failed"
        assert forge.ci_title == "CI"
        assert service.snapshot.forge.providers == ["github"]
        assert service.snapshot.summary["pull_requests_needing_review"] == 1
        assert service.snapshot.summary["ci_failed"] == 1
        assert service.snapshot.summary["forge_incomplete"] == 0

        reloaded = _service(tmp_path)
        assert reloaded.snapshot.items[0].forge.ci_status == "failed"
        assert reloaded.snapshot.items[0].forge.pull_requests[0]["number"] == 7
    finally:
        fixture.close()


def test_forge_snapshot_handles_malformed_and_error_rows(tmp_path):
    service = _service(tmp_path)
    empty = service.build_forge_snapshot(
        provider="gitlab", pull_requests=["bad", None], workflows=["bad"]
    )
    assert empty.status == "ok"
    assert empty.pull_requests == []
    assert empty.review_requested is None
    assert empty.ci_status == "unknown"

    failed = service.build_forge_snapshot(provider="gitlab", error="glab is not signed in")
    assert failed.status == "error"
    assert failed.error == "glab is not signed in"


def test_malformed_cache_falls_back_to_pending_snapshot(tmp_path):
    cache = tmp_path / "portfolio.json"
    cache.write_text("{not json", encoding="utf-8")

    service = _service(tmp_path)

    assert service.snapshot.items == []
    assert service.snapshot.local.status == "pending"
    assert service.snapshot.forge.status == "not_requested"
