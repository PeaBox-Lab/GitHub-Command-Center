"""Behavioral tests for the forge/tool/app extension layer."""

from __future__ import annotations

import json
import unittest
from unittest import mock

from github_command_center.providers import (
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

    def test_malformed_output_is_safe(self):
        provider = GitHubForgeProvider(lambda args: "not-json")
        self.assertEqual(provider.pull_requests(), [])
        self.assertEqual(provider.workflows(), [])


class ProviderRegistryTests(unittest.TestCase):
    def setUp(self):
        self.registry = ProviderRegistry(lambda args: "")

    def test_builtin_forges_are_registered(self):
        self.assertEqual(
            {"github", "gitlab"},
            {forge.info.id for forge in self.registry.forges()},
        )

    def test_registration_and_capabilities(self):
        tool = type("FakeTool", (), {"info": ProviderInfo("tool", "Tool", "tool", ("format",))})()
        launcher = type("FakeApp", (), {"info": ProviderInfo("app", "App", "app", ("browser",))})()
        self.registry.register_forge(FakeForge())
        self.registry.register_tool(tool)
        self.registry.register_launcher(launcher)
        self.assertEqual(self.registry.capabilities("forge"), ("pull_requests", "actions", "security", "releases", "issues"))
        self.assertEqual(self.registry.capabilities("tool"), ("format",))
        self.assertEqual(self.registry.capabilities("app"), ("browser",))
        self.assertIsNotNone(self.registry.forge("fake"))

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
        self.assertEqual({forge.info.id for forge in self.registry.forges()}, {"github", "gitlab"})
        self.assertTrue(self.registry.errors)


if __name__ == "__main__":
    unittest.main()
