"""CITATION.cff: GitHub's "Cite this repository" box reads it, so keep it true.

The standard library has no YAML parser, so this reads the few top-level keys as
text. It checks that the file names this repository and its licence, credits
contributors rather than a person nobody agreed to name, and makes no claim the
README forbids ("proof", or that Assay needs ounce-core).
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CFF = ROOT / "CITATION.cff"


def top_level(text: str) -> dict:
    keys = {}
    for line in text.splitlines():
        m = re.match(r'^([a-z-]+):\s*"?(.*?)"?\s*$', line)
        if m:
            keys[m.group(1)] = m.group(2)
    return keys


class TestCitation(unittest.TestCase):
    def setUp(self):
        self.text = CFF.read_text(encoding="utf-8")
        self.keys = top_level(self.text)

    def test_required_keys(self):
        for key in ("cff-version", "message", "title", "authors"):
            self.assertIn(key, self.keys)
        self.assertEqual(self.keys["cff-version"], "1.2.0")

    def test_names_this_repository_and_its_licence(self):
        self.assertEqual(self.keys["repository-code"],
                         "https://github.com/hffgzktbcc-blip/assay")
        self.assertEqual(self.keys["license"], "MIT")
        self.assertTrue((ROOT / "LICENSE").read_text().startswith("MIT License"))

    def test_credits_contributors(self):
        self.assertIn('- name: "Assay contributors"', self.text)

    def test_claims_stay_inside_the_readme(self):
        lowered = self.text.lower()
        self.assertNotRegex(lowered, r"\bproves?\b|\bproven\b")
        self.assertIn("not proof", lowered)
        self.assertNotIn("requires ounce-core", lowered)
        self.assertIn("needs no emulator", lowered)


if __name__ == "__main__":
    unittest.main()
