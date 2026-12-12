"""Behavioral tests for the forge/tool/app extension layer."""

from __future__ import annotations

import json
import unittest
from unittest import mock

from github_command_center.providers import (
    AzureDevOpsForgeProvider,
    BitbucketForgeProvider,
    GiteaForgeProvider,
    GitHubEnterpriseForgeProvider,
    GitHubForgeProvider,
    ProviderInfo,
    ProviderRegistry,
)
from github_command_center.providers import registry as registry_module


class FakeForge:
    def __init__(self, provider_id: str = "fake", kind: str = "forge"):
        self.info = ProviderInfo(provider_id, "Fake", kind, ("pull_requests", "issues"))

    def available(self) -> bool:
        return True

    def pull_requests(self, limit: int = 25) -> list[dict]:
        return [{"number": 1, "title": "Fake PR"}]


class GitHubProviderTests(unittest.TestCase):
    def test_available_checks_gh_cli(self):
        with mock.patch("github_command_center.providers.github.shutil.which", return_value="/usr/bin/gh"):
            self.assertTrue(GitHubForgeProvider(lambda args: "").available())
        with mock.patch("github_command_center.providers.github.shutil.which", return_value=None):
            self.assertFalse(GitHubForgeProvider(lambda args: "").available())

    def test_pull_requests_are_normalized(self):
        calls = []

        def runner(args):
            calls.append(args)
            return json.dumps([
                {"number": 7, "title": "Fix", "state": "OPEN", "author": {"login": "dev"}},
                "not-a-dict",
            ])

        provider = GitHubForgeProvider(runner)
        rows = provider.pull_requests(5)
        self.assertEqual(rows[0]["number"], 7)
        self.assertEqual(len(rows), 1)
        self.assertEqual(calls[0][:3], ("gh", "pr", "list"))
        self.assertIn("5", calls[0])

    def test_issues_are_normalized(self):
        calls = []

        def runner(args):
            calls.append(args)
            return json.dumps([
                {"number": 9, "title": "Bug", "state": "OPEN", "author": {"login": "dev"},
                 "url": "https://github.com/acme/app/issues/9"},
                "not-a-dict",
            ])

        provider = GitHubForgeProvider(runner)
        rows = provider.issues(6)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["number"], 9)
        self.assertEqual(rows[0]["state"], "open")
        self.assertEqual(rows[0]["author"], {"login": "dev"})
        self.assertEqual(calls[0][:3], ("gh", "issue", "list"))
        self.assertIn("6", calls[0])

    def test_my_work_flattens_status_inboxes(self):
        calls = []

        def runner(args):
            calls.append(args)
            return json.dumps([
                {"number": 3, "title": "Assigned", "state": "OPEN",
                 "author": {"login": "dev"}, "url": "https://github.com/acme/app/issues/3",
                 "category": "assignees"},
                {"number": 4, "title": "Review", "state": "open",
                 "author": {"login": "peer"}, "url": "https://github.com/acme/app/pull/4",
                 "category": "review_requested"},
            ])

        provider = GitHubForgeProvider(runner)
        rows = provider.my_work(8)
        self.assertEqual(len(rows), 4, "issue and PR status rows should both be included")
        self.assertEqual([row["kind"] for row in rows], ["Issue", "Issue", "Pull request", "Pull request"])
        self.assertEqual(rows[1]["category"], "review requested")
        self.assertEqual(rows[2]["author"], {"login": "dev"})
        self.assertEqual(calls[0][:3], ("gh", "issue", "status"))
        self.assertEqual(calls[1][:3], ("gh", "pr", "status"))
        self.assertTrue(all("--jq" in call for call in calls))

    def test_search_normalizes_issues_and_repositories(self):
        calls = []

        def runner(args):
            calls.append(args)
            if "repos" in args:
                return json.dumps([{
                    "fullName": "acme/cli", "name": "cli", "url": "https://github.com/acme/cli",
                    "visibility": "PUBLIC", "language": "Python",
                    "owner": {"login": "acme"},
                }])
            return json.dumps([{
                "number": 21, "title": "Crash on startup", "state": "OPEN",
                "author": {"login": "dev"}, "url": "https://github.com/acme/app/issues/21",
                "repository": {"nameWithOwner": "acme/app"},
            }])

        provider = GitHubForgeProvider(runner)
        issues = provider.search("bug label:crash", "issues", 7)
        repos = provider.search("cli", "repos", 3)
        self.assertEqual(issues[0]["kind"], "Issue")
        self.assertEqual(issues[0]["repository"], "acme/app")
        self.assertEqual(issues[0]["author"], {"login": "dev"})
        self.assertEqual(calls[0][:3], ("gh", "search", "issues"))
        self.assertIn("--", calls[0])
        self.assertEqual(calls[0][-1], "bug label:crash")
        self.assertIn("7", calls[0])
        self.assertEqual(repos[0]["kind"], "Repository")
        self.assertEqual(repos[0]["title"], "acme/cli")
        self.assertEqual(repos[0]["state"], "public")
        self.assertEqual(repos[0]["author"], {"login": "acme"})
        self.assertEqual(calls[1][:3], ("gh", "search", "repos"))
        with self.assertRaises(ValueError):
            provider.search("", "issues")
        with self.assertRaises(ValueError):
            provider.search("cli", "unknown")

    def test_repo_list_is_normalized_and_excludes_archived(self):
        calls = []

        def runner(args):
            calls.append(args)
            return json.dumps([
                {"nameWithOwner": "acme/app", "description": "Main app",
                 "visibility": "PUBLIC", "primaryLanguage": {"name": "Python"},
                 "url": "https://github.com/acme/app"},
                {"name": "utils", "isPrivate": True, "url": "https://github.com/acme/utils"},
                "not-a-dict",
            ])

        provider = GitHubForgeProvider(runner)
        rows = provider.repo_list(7)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["number"], "acme/app")
        self.assertEqual(rows[0]["title"], "Main app")
        self.assertEqual(rows[0]["state"], "public")
        self.assertEqual(rows[0]["author"], "Python")
        self.assertEqual(rows[1]["number"], "utils")
        self.assertEqual(rows[1]["state"], "private")
        self.assertEqual(rows[1]["author"], "")
        self.assertEqual(calls[0][:3], ("gh", "repo", "list"))
        self.assertIn("--no-archived", calls[0])
        self.assertIn("7", calls[0])

    def test_repository_actions_and_releases_are_normalized(self):
        calls = []

        def runner(args):
            calls.append(args)
            if "repo" in args:
                return json.dumps({
                    "nameWithOwner": "acme/app", "description": "Sample app",
                    "defaultBranchRef": {"name": "main"}, "url": "https://github.com/acme/app",
                    "visibility": "PUBLIC", "stargazerCount": 12,
                })
            if "release" in args:
                return json.dumps([
                    {"tagName": "v2.0.0", "name": "Release 2", "isLatest": True},
                    {"tagName": "v1.9.0", "name": "", "isPrerelease": True},
                ])
            return json.dumps([
                {"databaseId": 99, "displayTitle": "CI", "status": "COMPLETED",
                 "conclusion": "SUCCESS", "event": "push",
                 "url": "https://github.com/acme/app/actions/runs/99"},
            ])

        provider = GitHubForgeProvider(runner)
        repo = provider.repository()
        self.assertEqual(len(repo), 1)
        self.assertEqual(repo[0]["number"], "acme/app")
        self.assertEqual(repo[0]["title"], "Sample app")
        self.assertEqual(repo[0]["state"], "public")
        self.assertEqual(repo[0]["author"], "main")
        self.assertEqual(calls[0][:3], ("gh", "repo", "view"))

        actions = provider.actions(5)
        self.assertEqual(actions[0]["number"], 99)
        self.assertEqual(actions[0]["state"], "success")
        self.assertEqual(actions[0]["author"], "push")
        self.assertTrue(any("run" in call for call in calls))

        releases = provider.releases(4)
        self.assertEqual([row["state"] for row in releases], ["latest", "prerelease"])
        self.assertEqual(releases[0]["number"], "v2.0.0")
        self.assertEqual(releases[1]["title"], "v1.9.0")
        self.assertTrue(any("release" in call for call in calls))

    def test_pr_detail_includes_summary_and_checks(self):
        calls = []

        def runner(args):
            calls.append(args)
            if "checks" in args:
                return json.dumps([
                    {"name": "build", "state": "COMPLETED", "conclusion": "SUCCESS",
                     "link": "https://github.com/acme/app/runs/1"},
                ])
            return json.dumps({
                "number": 12, "title": "Fix", "state": "OPEN",
                "author": {"login": "dev"}, "url": "https://github.com/acme/app/pull/12",
                "headRefName": "fix", "baseRefName": "main",
                "mergeable": "MERGEABLE", "reviewDecision": "APPROVED",
                "reviews": [
                    {"author": {"login": "peer"}, "state": "APPROVED",
                     "body": "  Looks\ngood  "},
                    {"author": "bot", "state": "COMMENTED"},
                    "not-a-dict",
                ],
                "comments": [
                    {"author": {"login": "talker"}, "body": "  Please\nrebase  ",
                     "createdAt": "2026-01-02T00:00:00Z",
                     "url": "https://github.com/acme/app/pull/12#issuecomment-1"},
                    "not-a-dict",
                ],
            })

        provider = GitHubForgeProvider(runner)
        rows = provider.pr_detail(12)
        self.assertEqual(len(rows), 5)
        self.assertEqual(rows[0]["kind"], "Pull request")
        self.assertIn("fix", rows[0]["title"])
        self.assertIn("main", rows[0]["title"])
        self.assertEqual(rows[1]["kind"], "Check")
        self.assertEqual(rows[1]["title"], "build")
        self.assertEqual(rows[1]["state"], "success")
        self.assertEqual(rows[2]["kind"], "Review")
        self.assertEqual(rows[2]["title"], "Looks good")
        self.assertEqual(rows[2]["state"], "approved")
        self.assertEqual(rows[2]["author"], {"login": "peer"})
        self.assertEqual(rows[2]["url"], "")
        self.assertEqual(rows[3]["title"], "commented")
        self.assertEqual(rows[3]["author"], {"login": "bot"})
        self.assertEqual(rows[4]["kind"], "Comment")
        self.assertEqual(rows[4]["title"], "Please rebase")
        self.assertEqual(rows[4]["state"], "2026-01-02T00:00:00Z")
        self.assertEqual(rows[4]["author"], {"login": "talker"})
        self.assertEqual(
            rows[4]["url"], "https://github.com/acme/app/pull/12#issuecomment-1"
        )
        self.assertEqual(calls[0][:3], ("gh", "pr", "view"))
        self.assertEqual(calls[1][:3], ("gh", "pr", "checks"))
        with self.assertRaises(ValueError):
            provider.pr_detail("abc")
        with self.assertRaises(ValueError):
            provider.pr_detail(0)

    def test_pr_files_uses_name_only_diff_lines(self):
        calls = []

        def runner(args):
            calls.append(args)
            return "src/app.py\n  docs/readme.md  \n\n"

        provider = GitHubForgeProvider(runner)
        rows = provider.pr_files(12)
        self.assertEqual(len(rows), 2)
        self.assertEqual([row["kind"] for row in rows], ["File", "File"])
        self.assertEqual([row["number"] for row in rows], [1, 2])
        self.assertEqual(rows[0]["title"], "src/app.py")
        self.assertEqual(rows[1]["title"], "docs/readme.md")
        self.assertEqual(rows[0]["url"], "")
        self.assertEqual(calls[0][:3], ("gh", "pr", "diff"))
        self.assertEqual(calls[0][3], "12")
        self.assertIn("--name-only", calls[0])
        self.assertEqual(calls[0][-2:], ("--color", "never"))
        with self.assertRaises(ValueError):
            provider.pr_files("abc")

    def test_workflow_list_is_normalized_without_links(self):
        calls = []

        def runner(args):
            calls.append(args)
            return json.dumps([
                {"id": 7, "name": "CI", "path": ".github/workflows/ci.yml", "state": "active"},
                {"id": 8, "name": "Old", "path": ".github/workflows/old.yml",
                 "state": "disabled_manually"},
                "not-a-dict",
            ])

        provider = GitHubForgeProvider(runner)
        rows = provider.workflow_list(5)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["number"], 7)
        self.assertEqual(rows[0]["title"], "CI")
        self.assertEqual(rows[0]["state"], "active")
        self.assertEqual(rows[0]["author"], ".github/workflows/ci.yml")
        self.assertEqual(rows[0]["url"], "")
        self.assertEqual(rows[1]["state"], "disabled_manually")
        self.assertEqual(calls[0][:3], ("gh", "workflow", "list"))
        self.assertIn("5", calls[0])

    def test_cache_list_is_normalized_without_links(self):
        calls = []

        def runner(args):
            calls.append(args)
            return json.dumps([
                {"id": 11, "key": "pip-Linux-py3.10-" + "x" * 400,
                 "ref": "refs/heads/main", "sizeInBytes": 1572864},
                {"id": 12, "key": "npm-", "ref": "refs/pull/7/merge", "sizeInBytes": "bad"},
                "not-a-dict",
            ])

        provider = GitHubForgeProvider(runner)
        rows = provider.cache_list(5)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["number"], 11)
        self.assertEqual(len(rows[0]["title"]), 200)
        self.assertEqual(rows[0]["state"], "refs/heads/main")
        self.assertEqual(rows[0]["author"], "1.5 MB")
        self.assertEqual(rows[1]["author"], "")
        self.assertEqual(rows[0]["url"], "")
        self.assertEqual(calls[0][:3], ("gh", "cache", "list"))
        self.assertIn("5", calls[0])

    def test_issue_detail_includes_summary_and_comments(self):
        calls = []

        def runner(args):
            calls.append(args)
            return json.dumps({
                "number": 34, "title": "Broken link", "state": "OPEN",
                "author": {"login": "dev"}, "url": "https://github.com/acme/app/issues/34",
                "body": "The docs link is stale", "createdAt": "2026-01-01T00:00:00Z",
                "labels": [{"name": "bug"}, {"name": "docs"}, "ignored"],
                "comments": [
                    {"author": {"login": "peer"}, "body": "  Fixing\nnow  ",
                     "createdAt": "2026-01-02T00:00:00Z",
                     "url": "https://github.com/acme/app/issues/34#issuecomment-1"},
                    "not-a-dict",
                ],
            })

        provider = GitHubForgeProvider(runner)
        rows = provider.issue_detail(34)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["kind"], "Issue")
        self.assertIn("labels: bug, docs", rows[0]["title"])
        self.assertEqual(rows[0]["state"], "open")
        self.assertEqual(rows[0]["author"], {"login": "dev"})
        self.assertEqual(rows[1]["kind"], "Comment")
        self.assertEqual(rows[1]["title"], "Fixing now")
        self.assertEqual(rows[1]["state"], "2026-01-02T00:00:00Z")
        self.assertEqual(rows[1]["author"], {"login": "peer"})
        self.assertEqual(calls[0][:3], ("gh", "issue", "view"))
        self.assertTrue(any("comments" in item for item in calls[0]))
        with self.assertRaises(ValueError):
            provider.issue_detail("abc")
        with self.assertRaises(ValueError):
            provider.issue_detail(-1)

    def test_run_detail_includes_summary_and_jobs(self):
        calls = []

        def runner(args):
            calls.append(args)
            return json.dumps({
                "databaseId": 998877, "displayTitle": "CI on main",
                "status": "COMPLETED", "conclusion": "FAILURE", "event": "push",
                "headBranch": "main", "workflowName": "CI",
                "url": "https://github.com/acme/app/actions/runs/998877",
                "jobs": [
                    {"databaseId": 1, "name": "build", "conclusion": "SUCCESS",
                     "url": "https://github.com/acme/app/actions/runs/998877/job/1"},
                    {"number": 2, "name": "test", "status": "IN_PROGRESS"},
                    "not-a-dict",
                ],
            })

        provider = GitHubForgeProvider(runner)
        rows = provider.run_detail(998877)
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]["kind"], "Actions run")
        self.assertEqual(rows[0]["number"], 998877)
        self.assertEqual(rows[0]["state"], "failure")
        self.assertEqual(rows[0]["author"], "push")
        self.assertIn("CI", rows[0]["title"])
        self.assertIn("main", rows[0]["title"])
        self.assertEqual(rows[1]["kind"], "Job")
        self.assertEqual(rows[1]["title"], "build")
        self.assertEqual(rows[1]["state"], "success")
        self.assertEqual(rows[2]["title"], "test")
        self.assertEqual(rows[2]["state"], "in_progress")
        self.assertEqual(calls[0][:3], ("gh", "run", "view"))
        self.assertIn("998877", calls[0])
        self.assertTrue(any("jobs" in item for item in calls[0]))
        with self.assertRaises(ValueError):
            provider.run_detail("abc")

    def test_release_detail_includes_notes_and_assets(self):
        calls = []

        def runner(args):
            calls.append(args)
            return json.dumps({
                "tagName": "v3.96.0", "name": "Release 3.96", "body": "  New\nfeatures  ",
                "isDraft": False, "isPrerelease": True,
                "publishedAt": "2026-01-03T00:00:00Z",
                "url": "https://github.com/acme/app/releases/tag/v3.96.0",
                "assets": [
                    {"id": 5, "name": "app.zip", "contentType": "application/zip",
                     "downloadCount": 12},
                    "not-a-dict",
                ],
            })

        provider = GitHubForgeProvider(runner)
        rows = provider.release_detail("v3.96.0")
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]["kind"], "Release")
        self.assertEqual(rows[0]["number"], "v3.96.0")
        self.assertEqual(rows[0]["state"], "prerelease")
        self.assertEqual(rows[0]["author"], "2026-01-03T00:00:00Z")
        self.assertEqual(rows[1]["kind"], "Notes")
        self.assertEqual(rows[1]["title"], "New features")
        self.assertEqual(rows[2]["kind"], "Asset")
        self.assertEqual(rows[2]["title"], "app.zip")
        self.assertEqual(rows[2]["state"], "application/zip")
        self.assertEqual(rows[2]["author"], "12")
        self.assertEqual(rows[2]["url"], "", "asset rows must not trigger downloads")
        self.assertEqual(calls[0][:3], ("gh", "release", "view"))
        self.assertEqual(calls[0][3], "v3.96.0")
        for bad in ("", "has space", "-flag", "x" * 129):
            with self.assertRaises(ValueError):
                provider.release_detail(bad)

    def test_malformed_output_is_safe(self):
        provider = GitHubForgeProvider(lambda args: "not-json")
        self.assertEqual(provider.pull_requests(), [])
        self.assertEqual(provider.issues(), [])
        self.assertEqual(provider.my_work(), [])
        self.assertEqual(provider.search("cli"), [])
        self.assertEqual(provider.repository(), [])
        self.assertEqual(provider.repo_list(), [])
        self.assertEqual(provider.actions(), [])
        self.assertEqual(provider.releases(), [])
        self.assertEqual(provider.pr_detail(1), [])
        self.assertEqual(provider.issue_detail(1), [])
        self.assertEqual(provider.run_detail(1), [])
        self.assertEqual(provider.workflow_list(), [])
        self.assertEqual(provider.cache_list(), [])
        self.assertEqual(provider.release_detail("v1"), [])
        self.assertEqual(provider.workflows(), [])


class GitHubEnterpriseProviderTests(unittest.TestCase):
    def test_hostname_is_required_and_normalized(self):
        provider = GitHubEnterpriseForgeProvider(lambda args: "[]")
        self.assertFalse(provider.available())
        provider.configure(hostname="https://ghe.example.com/")
        self.assertEqual(provider.hostname, "ghe.example.com")
        self.assertEqual(provider.info.homepage, "https://ghe.example.com")
        with mock.patch(
            "github_command_center.providers.github_enterprise.shutil.which",
            return_value="/usr/bin/gh",
        ):
            self.assertTrue(provider.available())

    def test_pull_requests_use_hostname_and_normalize_api_rows(self):
        calls = []

        def runner(args):
            calls.append(args)
            return json.dumps([
                {
                    "number": 12,
                    "title": "Fix enterprise",
                    "state": "open",
                    "user": {"login": "dev"},
                    "html_url": "https://ghe.example.com/o/r/pull/12",
                }
            ])

        provider = GitHubEnterpriseForgeProvider(runner, hostname="ghe.example.com")
        rows = provider.pull_requests(7)
        self.assertEqual(rows[0]["number"], 12)
        self.assertEqual(rows[0]["author"]["login"], "dev")
        self.assertIn("--hostname", calls[0])
        self.assertIn("ghe.example.com", calls[0])
        self.assertTrue(any(item.startswith("repos/{owner}/{repo}/pulls") for item in calls[0]))


class GiteaProviderTests(unittest.TestCase):
    def test_gt_cli_command_and_rows(self):
        calls = []

        def runner(args):
            calls.append(args)
            if args[0] == "gt":
                return json.dumps([
                    {
                        "number": 4,
                        "title": "Gitea fix",
                        "state": "open",
                        "author": {"login": "dev"},
                        "url": "https://gitea.test/o/r/pulls/4",
                    }
                ])
            return "[]"

        with mock.patch(
            "github_command_center.providers.gitea.shutil.which",
            side_effect=lambda name: "/usr/bin/gt" if name == "gt" else None,
        ):
            provider = GiteaForgeProvider(runner, cli="auto", host="gitea.test")
            self.assertTrue(provider.available())
            rows = provider.pull_requests(9)
        self.assertEqual(calls[0][:3], ("gt", "--host", "gitea.test"))
        self.assertIn("pr", calls[0])
        self.assertEqual(rows[0]["number"], 4)
        self.assertEqual(rows[0]["url"], "https://gitea.test/o/r/pulls/4")

    def test_legacy_tea_cli_uses_index(self):
        calls = []

        def runner(args):
            calls.append(args)
            return json.dumps([
                {"index": 8, "title": "Forgejo fix", "state": "open", "author": "dev"}
            ])

        with mock.patch(
            "github_command_center.providers.gitea.shutil.which",
            side_effect=lambda name: "/usr/bin/tea" if name == "tea" else None,
        ):
            provider = GiteaForgeProvider(runner, cli="tea")
            rows = provider.pull_requests()
        self.assertEqual(calls[0][:2], ("tea", "pulls"))
        self.assertEqual(rows[0]["number"], 8)
        self.assertEqual(rows[0]["author"]["login"], "dev")


class AzureDevOpsProviderTests(unittest.TestCase):
    def test_pull_requests_use_context_and_normalize(self):
        calls = []

        def runner(args):
            calls.append(args)
            return json.dumps([
                {
                    "pullRequestId": 21,
                    "title": "Azure fix",
                    "status": "active",
                    "createdBy": {"uniqueName": "dev@example.com"},
                    "url": "https://dev.azure.com/o/_apis/git/pullRequests/21",
                }
            ])

        with mock.patch(
            "github_command_center.providers.azure_devops.shutil.which",
            return_value="/usr/bin/az",
        ):
            provider = AzureDevOpsForgeProvider(
                runner,
                organization="https://dev.azure.com/o",
                project="Demo",
                repository="api",
            )
            self.assertTrue(provider.available())
            rows = provider.pull_requests(4)
        self.assertIn("--organization", calls[0])
        self.assertIn("--project", calls[0])
        self.assertIn("--repository", calls[0])
        self.assertEqual(rows[0]["number"], 21)
        self.assertEqual(rows[0]["state"], "open")
        self.assertEqual(rows[0]["author"]["login"], "dev@example.com")


class BitbucketProviderTests(unittest.TestCase):
    def test_bkt_envelope_is_normalized(self):
        calls = []

        def runner(args):
            calls.append(args)
            return json.dumps(
                {
                    "pull_requests": [
                        {
                            "id": 42,
                            "title": "Cloud fix",
                            "state": "OPEN",
                            "author": {"nickname": "dev"},
                            "links": {"html": {"href": "https://bitbucket.org/o/r/pull-requests/42"}},
                        }
                    ]
                }
            )

        with mock.patch(
            "github_command_center.providers.bitbucket.shutil.which",
            side_effect=lambda name: "/usr/bin/bkt" if name == "bkt" else None,
        ):
            provider = BitbucketForgeProvider(runner, workspace="team", repository="api")
            self.assertTrue(provider.available())
            rows = provider.pull_requests(6)
        self.assertEqual(calls[0][:3], ("bkt", "pr", "list"))
        self.assertIn("--workspace", calls[0])
        self.assertEqual(rows[0]["number"], 42)
        self.assertEqual(rows[0]["state"], "open")
        self.assertEqual(rows[0]["author"]["login"], "dev")

    def test_bb_flat_json_is_supported(self):
        def runner(args):
            return json.dumps(
                [
                    {
                        "id": 7,
                        "title": "BB fix",
                        "state": "MERGED",
                        "author": {"display_name": "Tester"},
                        "url": "https://bitbucket.org/o/r/pull-requests/7",
                    }
                ]
            )

        with mock.patch(
            "github_command_center.providers.bitbucket.shutil.which",
            side_effect=lambda name: "/usr/bin/bb" if name == "bb" else None,
        ):
            provider = BitbucketForgeProvider(runner, cli="bb")
            rows = provider.pull_requests()
        self.assertEqual(rows[0]["state"], "closed")
        self.assertEqual(rows[0]["author"]["login"], "Tester")


class ProviderRegistryTests(unittest.TestCase):
    def setUp(self):
        self.registry = ProviderRegistry(lambda args: "")

    def test_builtin_forges_are_registered(self):
        self.assertEqual(
            {"github", "gitlab", "github_enterprise", "gitea", "azure_devops", "bitbucket"},
            {forge.info.id for forge in self.registry.forges()},
        )

    def test_registration_and_capabilities(self):
        tool = type("FakeTool", (), {"info": ProviderInfo("tool", "Tool", "tool", ("format",))})()
        launcher = type("FakeApp", (), {"info": ProviderInfo("app", "App", "app", ("browser",))})()
        self.registry.register_forge(FakeForge())
        self.registry.register_tool(tool)
        self.registry.register_launcher(launcher)
        self.assertEqual(
            self.registry.capabilities("forge"),
            (
                "pull_requests", "actions", "security", "releases", "issues",
                "my_work", "search", "repository", "repo_list", "pr_detail", "pr_files",
                "issue_detail", "run_detail", "workflow_list", "cache_list", "release_detail",
            ),
        )
        self.assertEqual(self.registry.capabilities("tool"), ("format",))
        self.assertEqual(self.registry.capabilities("app"), ("browser",))
        self.assertIsNotNone(self.registry.forge("fake"))

    def test_configure_forge_applies_local_settings(self):
        provider = self.registry.forge("gitea")
        self.registry.configure_forge("gitea", cli="tea", host="")
        self.assertEqual(provider.cli, "tea")
        self.assertIsNone(self.registry.configure_forge("missing"))

    def test_available_forges_filters_unavailable(self):
        unavailable = FakeForge("offline")
        unavailable.available = lambda: False
        self.registry.register_forge(unavailable)
        for forge in self.registry.forges():
            forge.available = lambda forge=forge: forge.info.id == "github"
        self.assertEqual([forge.info.id for forge in self.registry.available_forges()], ["github"])

    def test_entry_points_are_loaded_and_failures_are_recorded(self):
        good = mock.Mock()
        good.name = "good"
        good.load.return_value = lambda runner: FakeForge()
        bad = mock.Mock()
        bad.name = "bad"
        bad.load.side_effect = RuntimeError("broken plugin")
        unknown = mock.Mock()
        unknown.name = "unknown"
        unknown.load.return_value = lambda runner: type(
            "Unknown", (), {"info": ProviderInfo("unknown", "Unknown", "mystery")}
        )()
        with mock.patch.object(registry_module.metadata, "entry_points", return_value=[good, bad, unknown]):
            self.registry.load_entry_points()
        self.assertIsNotNone(self.registry.forge("fake"))
        self.assertTrue(any("bad" in error for error in self.registry.errors))
        self.assertTrue(any("mystery" in error for error in self.registry.errors))

    def test_entry_point_discovery_failure_is_non_fatal(self):
        with mock.patch.object(
            registry_module.metadata,
            "entry_points",
            side_effect=RuntimeError("no metadata"),
        ):
            self.registry.load_entry_points()
        self.assertEqual(
            {forge.info.id for forge in self.registry.forges()},
            {"github", "gitlab", "github_enterprise", "gitea", "azure_devops", "bitbucket"},
        )
        self.assertTrue(self.registry.errors)


if __name__ == "__main__":
    unittest.main()
