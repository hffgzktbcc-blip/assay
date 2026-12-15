import hashlib
import importlib.util
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / 'examples' / 'palmer-penguin-sdi'
DATA = EXAMPLE / 'data' / 'penguins_raw.csv'
FETCH = EXAMPLE / 'fetch_data.py'
CHECK = EXAMPLE / 'check.py'
RERUN = EXAMPLE / 'rerun.py'


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestPins(unittest.TestCase):
    def setUp(self):
        self.fetch = load(FETCH, 'fetch_penguin')

    def test_every_pin_is_well_formed(self):
        self.assertRegex(self.fetch.SHA256, r'^[0-9a-f]{64}$')
        self.assertRegex(self.fetch.COMMIT, r'^[0-9a-f]{40}$')
        self.assertIn(self.fetch.COMMIT, self.fetch.URL)
        self.assertGreater(self.fetch.SIZE, 0)

    def test_fetch_refuses_wrong_bytes(self):
        self.assertIsNotNone(self.fetch.verify(b'not the data'))
        # a truncated but correctly sized blob must fail on the hash, not the size
        self.assertIsNotNone(self.fetch.verify(b'\0' * self.fetch.SIZE))

    def test_fetch_wrong_bytes_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.fetch.DEST = Path(tmp) / 'penguins_raw.csv'
            fake = mock.MagicMock()
            fake.__enter__.return_value.read.return_value = b'not the data\n'
            with mock.patch.object(self.fetch.urllib.request, 'urlopen', return_value=fake):
                self.assertEqual(self.fetch.main([]), 1)
            self.assertFalse(self.fetch.DEST.exists())

    def test_fetch_writes_right_bytes(self):
        data = b'species,sex\nAdelie,MALE\n'
        self.fetch.SIZE = len(data)
        self.fetch.SHA256 = hashlib.sha256(data).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            self.fetch.DEST = Path(tmp) / 'penguins_raw.csv'
            fake = mock.MagicMock()
            fake.__enter__.return_value.read.return_value = data
            with mock.patch.object(self.fetch.urllib.request, 'urlopen', return_value=fake):
                self.assertEqual(self.fetch.main([]), 0)
            self.assertEqual(self.fetch.DEST.read_bytes(), data)

    def test_data_is_git_ignored(self):
        ignored = (ROOT / '.gitignore').read_text()
        self.assertIn('examples/palmer-penguin-sdi/data/', ignored)
        self.assertIn('examples/palmer-penguin-sdi/out.txt', ignored)

    def test_no_data_committed(self):
        for path in EXAMPLE.rglob('*'):
            if not path.is_file() or 'data' in path.relative_to(EXAMPLE).parts:
                continue
            self.assertNotEqual(path.suffix, '.csv', path)
            self.assertNotEqual(path.name, 'penguins_raw.csv', path)

    def test_no_home_paths_or_names(self):
        home = re.compile(r'/Users/|/home/|' + re.escape(Path.home().name), re.IGNORECASE)
        for path in EXAMPLE.rglob('*'):
            if not path.is_file() or 'data' in path.relative_to(EXAMPLE).parts:
                continue
            if path.suffix in ('.md', '.py', '.txt'):
                self.assertIsNone(home.search(path.read_text(errors='replace')),
                                  '%s mentions a home path or a real name' % path)

    def test_rerun_pins_match_the_files(self):
        rerun = load(RERUN, 'rerun_penguin')
        self.assertEqual(rerun.CHECK_SHA, hashlib.sha256(CHECK.read_bytes()).hexdigest())
        self.assertEqual(rerun.EXPECTED_SHA,
                         hashlib.sha256((EXAMPLE / 'expected-out.txt').read_bytes()).hexdigest())


class TestCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.check = load(CHECK, 'check_penguin')

    def test_refuses_a_wrong_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / 'penguins_raw.csv'
            fake.write_bytes(b'a,b\n1,2\n')
            problem = self.check.verify_file(fake, self.check.PINNED['penguins_raw.csv'])
            self.assertIsNotNone(problem)
            self.assertIn('sha256', problem)

    def test_missing_file_is_refused(self):
        problem = self.check.verify_file('/nonexistent/file.csv', '0' * 64)
        self.assertEqual(problem, 'missing')

    def test_the_claim_is_checkable(self):
        """Positive control passes and the label swap fails: needs the fetched data."""
        if not DATA.is_file():
            self.skipTest('data not fetched (run fetch_data.py); no network in CI')
        check = self.check
        rows = check.read_rows()
        primary = check.compute_sdis(rows, clutch_filter=True)
        swapped = check.compute_sdis(rows, clutch_filter=True, swap_sexes=True)
        self.assertEqual(check.set_counts(rows, clutch_filter=True),
                         {'Adelie': 132, 'Chinstrap': 54, 'Gentoo': 112})
        self.assertTrue(check.passes(primary))
        self.assertEqual(check.count_within(primary), 12)
        self.assertFalse(check.passes(swapped))
        self.assertEqual(check.count_within(swapped), 0)

    def test_the_recorded_output_matches(self):
        if not DATA.is_file():
            self.skipTest('data not fetched (run fetch_data.py); no network in CI')
        expected = (EXAMPLE / 'expected-out.txt').read_text()
        got = subprocess.run([sys.executable, str(CHECK)], capture_output=True,
                             text=True, check=True).stdout
        self.assertEqual(hashlib.sha256(got.encode()).hexdigest(),
                         hashlib.sha256(expected.encode()).hexdigest())


if __name__ == '__main__':
    unittest.main()
