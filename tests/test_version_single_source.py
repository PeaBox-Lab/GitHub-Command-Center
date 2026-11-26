"""Guard the single source of truth for the product version."""

import re
import sys
from pathlib import Path
import unittest

from github_command_center import __version__

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
SCANNED_FILES = (
    ROOT / "pyproject.toml",
    ROOT / "packaging" / "installer.iss",
    ROOT / ".github" / "workflows" / "ci.yml",
    ROOT / "github_command_center" / "app.py",
    ROOT / "github_command_center" / "local_git_gui.py",
    *sorted(SCRIPTS.glob("*.py")),
)
VERSION_RE = re.compile(r"\b3\.\d+\.\d+\b")


class VersionSingleSourceTests(unittest.TestCase):
    def test_all_scripts_agree_with_package_version(self):
        sys.path.insert(0, str(SCRIPTS))
        try:
            from version_info import project_version
        finally:
            sys.path.pop(0)
        self.assertEqual(project_version(), __version__)

    def test_no_stale_version_literals_in_code_or_config(self):
        for path in SCANNED_FILES:
            with self.subTest(path=path.relative_to(ROOT).as_posix()):
                text = path.read_text(encoding="utf-8")
                found = {value for value in VERSION_RE.findall(text) if value != __version__}
                self.assertFalse(found, f"{path.name} contains stale versions: {sorted(found)}")

    def test_release_readiness_gate_derives_version(self):
        text = (ROOT / "scripts/release_readiness_gate.py").read_text(encoding="utf-8")
        self.assertIn("project_version()", text)
        self.assertNotIn("'3.81.0'", text)


if __name__ == "__main__":
    unittest.main()
