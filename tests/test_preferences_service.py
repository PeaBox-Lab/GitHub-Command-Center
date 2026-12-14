import tempfile
import unittest
from pathlib import Path
from github_command_center.services import PreferencesService
class PreferencesServiceTests(unittest.TestCase):
    def test_defaults_and_atomic_roundtrip(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"preferences.json";s=PreferencesService(p);self.assertEqual(s.load()["default_branch"],"main");s.save({"theme":"alt","history_limit":500});v=s.load();self.assertEqual(v["theme"],"alt");self.assertEqual(v["history_limit"],500);self.assertTrue(v["confirm_destructive"])
    def test_invalid_json_falls_back(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"preferences.json";p.write_text("bad",encoding="utf-8");self.assertEqual(PreferencesService(p).load()["theme"],"clam")
    def test_update_merges_without_losing_defaults(self):
        with tempfile.TemporaryDirectory() as folder:
            s=PreferencesService(Path(folder)/"preferences.json")
            values=s.update(theme_mode="dark",last_repo="/tmp/demo")
            self.assertEqual(values["theme_mode"],"dark")
            self.assertEqual(values["last_repo"],"/tmp/demo")
            self.assertTrue(values["confirm_destructive"])
    def test_recents_are_unique_bounded_and_most_recent_first(self):
        with tempfile.TemporaryDirectory() as folder:
            s=PreferencesService(Path(folder)/"preferences.json")
            for command in ("changes","history","changes","sync"):
                s.remember_command(command,limit=2)
            self.assertEqual(s.load()["recents"],["sync","changes"])
    def test_favorite_toggles(self):
        with tempfile.TemporaryDirectory() as folder:
            s=PreferencesService(Path(folder)/"preferences.json")
            self.assertEqual(s.toggle_favorite("changes"),["changes"])
            self.assertEqual(s.toggle_favorite("changes"),[])
if __name__=="__main__":unittest.main()

