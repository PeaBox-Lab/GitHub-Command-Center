import unittest
from unittest.mock import patch

from github_command_center.ui import command_registry as registry


class CommandRegistryTests(unittest.TestCase):
    def test_all_commands_resolve_to_a_factory(self):
        self.assertGreater(len(registry.COMMANDS), 30)
        for command in registry.COMMANDS:
            with self.subTest(command=command.id):
                self.assertIsNotNone(command.resolve())

    def test_ids_are_unique(self):
        ids = [command.id for command in registry.COMMANDS]
        self.assertEqual(len(ids), len(set(ids)))

    def test_fuzzy_search_prefers_exact_and_prefix_matches(self):
        text = "review changes stage commit diff"
        self.assertGreater(registry.fuzzy_score(text, "review"), registry.fuzzy_score(text, "rvw"))
        self.assertEqual(registry.fuzzy_score(text, "zzz"), -1)
        self.assertEqual(registry.fuzzy_score(text, ""), 0)

    def test_search_filters_by_category(self):
        results = registry.search("recover", category="Recover")
        self.assertTrue(results)
        self.assertTrue(all(command.category == "Recover" for command in results))

    def test_natural_language_query_finds_relevant_tool(self):
        results = registry.search("lost commit")
        self.assertIn("recovery", [command.id for command in results[:5]])

    def test_capability_availability(self):
        command = registry.get("pull-requests")
        with patch("shutil.which", return_value=None):
            self.assertFalse(command.available())
            self.assertIn("GitHub CLI", command.unavailable_reason())


if __name__ == "__main__":
    unittest.main()
