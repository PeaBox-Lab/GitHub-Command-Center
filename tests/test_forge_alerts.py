"""Aggregated forge alerts normalize every provider without hiding failures."""

from __future__ import annotations

import json

from github_command_center.providers import GitHubForgeProvider, ProviderInfo
from github_command_center.services.forge_alerts_service import ForgeAlertsService


class StubForge:
    def __init__(
        self,
        provider_id: str,
        *,
        capabilities=("security",),
        rows=(),
        error: str = "",
    ) -> None:
        self.info = ProviderInfo(provider_id, provider_id.title(), "forge", capabilities)
        self.rows = rows
        self.error = error
        self.calls: list[int] = []

    def security_alerts(self, limit: int = 25):
        self.calls.append(limit)
        if self.error:
            raise RuntimeError(self.error)
        return self.rows


def test_collect_normalizes_rows_from_several_forges():
    github = StubForge(
        "github",
        rows=[
            {
                "number": 7,
                "state": "OPEN",
                "severity": "high",
                "summary": "Outdated package",
                "package": {"name": "requests"},
                "html_url": "https://example.test/7",
            },
            "bad row",
        ],
    )
    gitlab = StubForge(
        "gitlab",
        rows=[{"id": 4, "status": "opened", "level": "medium", "title": "Weak rule", "url": "https://example.test/4"}],
    )
    service = ForgeAlertsService()

    report = service.collect([github, gitlab], limit=10)

    assert report.providers == ["github", "gitlab"]
    assert report.issues == []
    assert [alert.severity for alert in report.alerts] == ["high", "medium"]
    assert report.alerts[0].package == "requests"
    assert report.alerts[1].title == "Weak rule"
    assert github.calls == [10]
    assert json.loads(report.to_json())["alerts"][0]["provider"] == "github"


def test_collect_isolates_errors_and_unsupported_providers():
    broken = StubForge("broken", error="not signed in")
    unsupported = StubForge("gitea", capabilities=("pull_requests",))
    missing_method = StubForge("azure", capabilities=("security",))
    missing_method.security_alerts = None
    service = ForgeAlertsService()

    report = service.collect([broken, unsupported, missing_method])

    assert report.alerts == []
    assert report.providers == []
    assert [issue.reason for issue in report.issues] == [
        "not signed in",
        "Security alerts not supported",
        "Provider does not implement security_alerts",
    ]
    assert report.summary == "No forge exposes security alerts yet"


def test_collect_tolerates_generators_and_invalid_rows():
    class GeneratorForge(StubForge):
        def security_alerts(self, limit=25):
            return (row for row in self.rows)

    provider = GeneratorForge("generator", rows=[{"severity": "low", "title": "Minor"}])
    report = ForgeAlertsService().collect([provider], limit=1)

    assert [alert.severity for alert in report.alerts] == ["low"]


def test_github_security_alerts_combines_dependabot_and_code_scanning():
    calls: list[tuple[str, ...]] = []

    def runner(args):
        calls.append(tuple(args))
        if any("dependabot" in part for part in args):
            return json.dumps(
                [
                    {
                        "number": 3,
                        "state": "open",
                        "severity": "high",
                        "summary": "Vulnerable dependency",
                        "package": "flask",
                        "html_url": "https://example.test/3",
                    }
                ]
            )
        if any("code-scanning" in part for part in args):
            return json.dumps(
                [
                    {
                        "number": 9,
                        "state": "open",
                        "severity": "medium",
                        "summary": "Unsafe call",
                    }
                ]
            )
        return "[]"

    rows = GitHubForgeProvider(runner).security_alerts(5)

    assert [row["number"] for row in rows] == [3, 9]
    assert calls[0][:3] == ("gh", "api", "repos/{owner}/{repo}/dependabot/alerts")
    assert calls[1][:3] == ("gh", "api", "repos/{owner}/{repo}/code-scanning/alerts")
