import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "checks" / "paper-2610.19328" / "fetch_repo.py"
spec = importlib.util.spec_from_file_location("fetch_repo_2610", PATH)
fetch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fetch)


class TestJwstFetch(unittest.TestCase):
    def test_the_pin_is_a_full_commit_id(self):
        self.assertRegex(fetch.COMMIT, r"^[0-9a-f]{40}$")

    def test_the_authors_data_is_not_committed(self):
        self.assertIn("checks/paper-2610.19328/repo/", (ROOT / ".gitignore").read_text())
        self.assertFalse((PATH.parent / "repo").is_dir() and not (PATH.parent / "repo" / ".git").exists())

    def test_check_names_the_fetch_step_when_data_is_missing(self):
        text = (PATH.parent / "check.py").read_text()
        self.assertIn("run fetch_repo.py first", text)

    def test_no_machine_paths_in_the_extractor(self):
        self.assertNotIn("/Users/", (PATH.parent / "extract_tables.py").read_text())


if __name__ == "__main__":
    unittest.main()
