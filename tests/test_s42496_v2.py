"""Tests for examples/s42496-v2/: the rulings-compliant receipt beside legacy v1.

Run from the repository root:  python3 -m unittest discover -s tests

Expected hashes are not invented: they are recomputed here from the real v1
files already in the repo (examples/s42496/check.py and expected-out.txt),
which are also pinned in examples/s42496/RECEIPT.md and SPEC.md "Hashes".
"""
import hashlib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
V1 = ROOT / 'examples' / 's42496'
V2 = ROOT / 'examples' / 's42496-v2'


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class S42496V2Receipt(unittest.TestCase):
    def setUp(self):
        self.receipt = (V2 / 'RECEIPT.md').read_text()
        self.readme = (V2 / 'README.md').read_text()

    def test_verdict_defaults_to_could_not_check(self):
        # Owner ruling 3 (SPEC.md "Owner rulings"): where the authors' inputs
        # are not printed, the verdict defaults to "could not check".
        self.assertIn('**Verdict: could not check.**', self.receipt)
        self.assertNotIn('**Verdict: does not reproduce', self.receipt)

    def test_v1_hashes_visible_and_match_real_v1_files(self):
        # Owner ruling 2: the earlier version's hashes stay visible. Source:
        # the real v1 files in this repo, recomputed (not copied by hand).
        for name in ('check.py', 'expected-out.txt'):
            self.assertIn(sha256(V1 / name), self.receipt, name)
        for label in ('check.py SHA-256', 'expected-out.txt SHA-256'):
            self.assertIn(label, self.receipt)

    def test_real_data_present_and_missing_are_listed(self):
        # Owner ruling 1: list what was available and what was not, by name.
        # Missing items are named in examples/s42496/CLAIMS.md ("What the
        # paper does not print") and examples/s42496/RECEIPT.md ("Reading
        # this fairly").
        for phrase in ('Present', 'Missing'):
            self.assertIn(phrase, self.receipt)
        for phrase in ("authors' initial states", 'integrator', 'DU',
                       'TU', 'Moon radius', 'more digits of C0 and x0'):
            self.assertIn(phrase, self.receipt)
        self.assertIn('Table 2', self.receipt)

    def test_v1_referenced_by_path_not_copied(self):
        for rel in ('examples/s42496/check.py', 'examples/s42496/rerun.py',
                    'examples/s42496/expected-out.txt',
                    'examples/s42496/CLAIMS.md', 'examples/s42496/RECEIPT.md'):
            self.assertIn(rel, self.receipt)
            self.assertTrue((ROOT / rel).is_file(), rel)
        # The v1 full output is referenced, not duplicated into v2.
        dumped = next(l for l in (V1 / 'expected-out.txt').read_text().splitlines()
                      if l.startswith('Orbit (a):'))
        self.assertNotIn(dumped, self.receipt)

    def test_what_changed_from_v1_is_disclosed(self):
        self.assertIn('What changed from v1', self.receipt)
        self.assertIn('v1 was not edited', self.receipt)
        self.assertIn('s42496-v2', self.readme)
        self.assertIn('legacy', self.readme)


if __name__ == '__main__':
    unittest.main()
