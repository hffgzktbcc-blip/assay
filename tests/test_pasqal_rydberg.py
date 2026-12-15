import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EX = ROOT / "examples" / "pasqal-rydberg"


class TestPasqalRydberg(unittest.TestCase):
    def test_check_matches_expected_output_and_control_flips(self):
        proc = subprocess.run(
            [sys.executable, str(EX / "check.py")],
            capture_output=True,
            text=True,
            check=True,
        )
        expected = (EX / "expected-out.txt").read_text(encoding="utf-8")
        self.assertEqual(proc.stdout, expected)
        lines = proc.stdout.strip().splitlines()
        self.assertEqual(len(lines), 2)
        self.assertIn("verdict=PASS", lines[0])
        self.assertIn("verdict=FAIL", lines[1])

    def test_no_home_paths_or_proof_wording(self):
        home = re.compile(r"/Users/|/home/", re.IGNORECASE)
        for p in EX.iterdir():
            if p.is_file():
                text = p.read_text(encoding="utf-8")
                self.assertIsNone(home.search(text), str(p))
                self.assertNotRegex(text, r"\bproof\b", str(p))


if __name__ == "__main__":
    unittest.main()
