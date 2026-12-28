"""The dependency audit must cover every package the tests install.

tests.yml installs pinned packages for the unit tests; trust-scan.yml runs pip-audit
on a list it writes itself. Until 28 Dec 2026 that list held numpy only while the tests
also installed scipy, so scipy was never audited. This test reads both workflow files
as text (no YAML parser is needed) and requires the same pinned set.
"""
import re
import unittest
from pathlib import Path

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"
PIN = re.compile(r"\b([A-Za-z][A-Za-z0-9_.-]*==[0-9][A-Za-z0-9_.+-]*)")


def installed_by_tests() -> set:
    text = (WORKFLOWS / "tests.yml").read_text()
    lines = [l for l in text.splitlines() if "pip install" in l]
    return {pin for l in lines for pin in PIN.findall(l)}


def audited() -> set:
    text = (WORKFLOWS / "trust-scan.yml").read_text()
    lines = [l for l in text.splitlines() if "requirements.txt" in l and ">" in l]
    return {pin for l in lines for pin in PIN.findall(l)}


class TestAuditCoversTestDependencies(unittest.TestCase):
    def test_the_same_pins(self):
        tested = installed_by_tests()
        self.assertTrue(tested, "found no pinned packages in tests.yml")
        self.assertEqual(audited(), tested)


if __name__ == "__main__":
    unittest.main()
