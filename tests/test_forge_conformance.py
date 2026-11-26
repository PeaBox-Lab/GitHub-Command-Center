"""One review flow, exercised against every built-in forge adapter.

Fixtures are recorded JSON shapes; no test touches the network.
"""

from __future__ import annotations

import json
import unittest
from unittest import mock

from github_command_center.providers import GitHubForgeProvider, GitLabForgeProvider

FIXTURES = {
    "github": [{
        "number": 12,
        "title": "Fix login",
        "state": "OPEN",
        "author": {"login": "alice"},
        "url": "https://github.com/acme/app/pull/12",
    }],
    "gitlab": [{
        "iid": 12,
        "title": "Fix login",
        "state": "opened",
        "author": {"username": "alice"},
        "web_url": "https://gitlab.com/acme/app/-/merge_requests/12",
    }],
}
CLI = {"github": "gh", "gitlab": "glab"}


def make_providers(runner):
    return {
        "github": GitHubForgeProvider(runner),
        "gitlab": GitLabForgeProvider(runner),
    }


class ForgeConformanceTests(unittest.TestCase):
    def test_provider_info_contract(self):
        for key, provider in make_providers(lambda args: "").items():
            with self.subTest(forge=key):
                info = provider.info
                self.assertEqual(info.kind, "forge")
                self.assertEqual(info.id, key)
                self.assertTrue(info.name)
                self.assertIn("pull_requests", info.capabilities)
                self.assertTrue(info.homepage.startswith("https://"))

    def test_availability_follows_cli_install(self):
        for key, provider in make_providers(lambda args: "").items():
            with self.subTest(forge=key):
                target = f"github_command_center.providers.{key}.shutil.which"
                with mock.patch(target, return_value=None):
                    self.assertFalse(provider.available())
                with mock.patch(target, return_value=f"/usr/bin/{CLI[key]}"):
                    self.assertTrue(provider.available())

    def test_review_queue_gets_one_normalized_shape(self):
        rows_by_forge = {}
        for key in FIXTURES:
            calls = []

            def runner(args, *, key=key, calls=calls):
                calls.append(args)
                return json.dumps(FIXTURES[key])

            provider = make_providers(runner)[key]
            rows = provider.pull_requests(7)
            with self.subTest(forge=key):
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0]["number"], 12)
                self.assertEqual(rows[0]["title"], "Fix login")
                self.assertEqual(rows[0]["author"], {"login": "alice"})
                self.assertTrue(rows[0]["url"].startswith("https://"))
                self.assertEqual(calls[0][0], CLI[key])
            rows_by_forge[key] = rows[0]
        github_row, gitlab_row = rows_by_forge["github"], rows_by_forge["gitlab"]
        self.assertEqual(set(github_row), set(gitlab_row))
        self.assertEqual(
            {key: value for key, value in github_row.items() if key != "url"},
            {key: value for key, value in gitlab_row.items() if key != "url"},
        )
        self.assertEqual(github_row["state"], "open")

    def test_broken_cli_output_is_safe(self):
        for key, provider in make_providers(lambda args: " gibberish ").items():
            with self.subTest(forge=key):
                self.assertEqual(provider.pull_requests(), [])

    def test_gitlab_self_managed_hostname_is_forwarded(self):
        calls = []
        provider = GitLabForgeProvider(
            lambda args: calls.append(args) or json.dumps(FIXTURES["gitlab"]),
            hostname="https://gitlab.example.com/",
        )
        provider.pull_requests(3)
        self.assertEqual(
            calls[0],
            ("glab", "--hostname", "gitlab.example.com", "mr", "list", "--output", "json", "--per-page", "3"),
        )


if __name__ == "__main__":
    unittest.main()
