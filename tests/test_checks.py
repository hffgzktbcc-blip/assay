import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from assay.checks import load_check

CHECKS = ROOT / "checks"
HOME_PATH = re.compile(r"/Users/|/home/|/var/folders/")


class TestShippedChecks(unittest.TestCase):
    def test_every_check_loads_and_its_files_are_present(self):
        found = sorted(CHECKS.glob("*/check.json"))
        self.assertTrue(found, "no checks found")
        for path in found:
            check = load_check(path)
            self.assertEqual(check["id"], path.parent.name)
            for name in [check["script"], *check["inputs"]]:
                self.assertTrue((path.parent / name).is_file(), f"{check['id']}: {name}")

    def test_no_home_paths(self):
        for path in CHECKS.rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts:
                self.assertIsNone(HOME_PATH.search(path.read_text()), path.relative_to(ROOT))


if __name__ == "__main__":
    unittest.main()
