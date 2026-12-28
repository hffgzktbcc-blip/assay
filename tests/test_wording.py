""""Pre-registered" is a claim about history, so the docs may only make it with a source.

A rule is pre-registered when it was fixed, and recorded somewhere a reader can check,
before the data was seen. When a check's rule and its recorded result arrive in the same
commit, git cannot show which came first, so the docs must not call that rule
pre-registered (examples/pasqal-rydberg/CLAIMS.md states this test; the Majorana receipt
was corrected the same way in #34 and #35).

This test fails when a check's or example's Markdown says "pre-registered" without
negating it on the same line ("not pre-registered", "not shown to be pre-registered").
The few files whose use was reviewed are listed in ALLOWED with the reason, so a new use
has to be argued for in review rather than slipping in. Scripts and recorded outputs are
not scanned: their wording is pinned by hashes and recorded receipts, and a later version
changes it, never a silent edit.
"""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

CLAIM = re.compile(r"pre-?registered", re.IGNORECASE)
NEGATED = re.compile(r"\bnot\b[^.;]*pre-?registered|pre-?registered[^.;]*\bnot\b", re.IGNORECASE)

# Reviewed uses: (path, phrase the line must contain; "" for any line in the file).
# Starlink: control 1 is labelled the v1 pre-data control; its wording was settled on
# 21-22 Dec 2026 (#32, #42), and its v1 lives in the older private orchestrator,
# outside this repository.
ALLOWED = (
    ("checks/paper-2605.19850/CLAIMS.md", ""),
    ("checks/paper-2605.19850/RECEIPT.md", ""),
    ("checks/README.md", "pre-data pre-registered negative control"),
)


def allowed(rel: str, line: str) -> bool:
    return any(rel == path and phrase in line for path, phrase in ALLOWED)


def offending_lines(root: Path):
    found = []
    for folder in ("checks", "examples"):
        for path in sorted((root / folder).rglob("*.md")):
            rel = path.relative_to(root).as_posix()
            for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if CLAIM.search(line) and not NEGATED.search(line):
                    found.append((rel, n, line.strip()))
    return found


class TestPreRegisteredWording(unittest.TestCase):
    def test_every_claim_of_pre_registration_is_negated_or_reviewed(self):
        bad = [(rel, n, line) for rel, n, line in offending_lines(ROOT)
               if not allowed(rel, line)]
        self.assertEqual(bad, [], "say 'fixed before the recorded run' or 'stated here; "
                                  "not pre-registered' unless a registration can be cited")

    def test_the_scan_catches_a_bare_claim(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "checks" / "x").mkdir(parents=True)
            (root / "checks" / "x" / "CLAIMS.md").write_text(
                "| rule (pre-registered) |\nThis rule is not pre-registered.\n")
            self.assertEqual([n for _, n, _ in offending_lines(root)], [1])


if __name__ == "__main__":
    unittest.main()
