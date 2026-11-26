import tempfile
import unittest
from pathlib import Path

from github_command_center.services import GitService
from github_command_center.services.workspace_discovery import (
    discover_repositories,
    find_git_repos,
    inspect_repo,
)


class WorkspaceDiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.repo = self.root / "apps" / "demo"
        self.repo.mkdir(parents=True)
        service = GitService(self.repo)
        service.text("init", "-b", "main")
        (self.repo / "notes.txt").write_text("draft\n", encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def test_finds_nested_repository_and_skips_dependency_folders(self):
        decoy = self.root / "node_modules" / "package"
        decoy.mkdir(parents=True)
        GitService(decoy).text("init", "-b", "main")
        found = find_git_repos(self.root)
        self.assertEqual(found, [self.repo.resolve()])

    def test_inspect_repo_reports_branch_and_changes(self):
        info = inspect_repo(self.repo)
        self.assertTrue(info.valid)
        self.assertEqual(info.branch, "main")
        self.assertEqual(info.changed, 1)
        self.assertEqual(info.health, "Uncommitted work")
        self.assertIn("1 change", info.summary)

    def test_discover_repositories_returns_infos(self):
        infos = discover_repositories(self.root)
        self.assertEqual([info.name for info in infos], ["demo"])
        self.assertEqual(infos[0].path, self.repo.resolve())

    def test_missing_path_is_ignored(self):
        self.assertEqual(find_git_repos(self.root / "missing"), [])


if __name__ == "__main__":
    unittest.main()
