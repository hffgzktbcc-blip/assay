import hashlib
import importlib.util
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / 'examples' / 'retracted-majorana'
DATA = EXAMPLE / 'data' / 'Quantized_Majorana_Conductance'
FETCH = EXAMPLE / 'fetch_data.py'
CHECK = EXAMPLE / 'check.py'

try:
    import numpy  # noqa: F401
    HAVE_NUMPY = True
except ImportError:
    HAVE_NUMPY = False


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestPins(unittest.TestCase):
    def setUp(self):
        self.fetch = load(FETCH, 'fetch_data')

    def test_every_pin_is_a_full_sha256(self):
        for name, pin in self.fetch.EXTRACT.items():
            self.assertRegex(pin, r'^[0-9a-f]{64}$', name)
        self.assertRegex(self.fetch.SHA256, r'^[0-9a-f]{64}$')

    def test_fetch_refuses_wrong_bytes(self):
        self.assertIsNotNone(self.fetch.verify(b'not the archive'))
        # a truncated but correctly sized blob must fail on the hash, not the size
        self.assertIsNotNone(self.fetch.verify(b'\0' * self.fetch.SIZE))

    def test_fetch_extracts_what_check_reads(self):
        if not HAVE_NUMPY:
            self.skipTest('numpy not installed')
        check = load(CHECK, 'check')
        for name in check.PINNED:
            self.assertEqual(self.fetch.EXTRACT.get(name), check.PINNED[name], name)

    def test_data_is_git_ignored(self):
        ignored = (ROOT / '.gitignore').read_text()
        self.assertIn('examples/retracted-majorana/data/', ignored)

    def test_no_data_committed(self):
        for path in EXAMPLE.rglob('*'):
            if not path.is_file() or 'data' in path.relative_to(EXAMPLE).parts:
                continue
            self.assertNotIn(path.suffix, ('.zip', '.npy', '.xlsx'), path)
            self.assertNotIn(path.name, ('Fig_2a_raw.txt', 'Fig_2a.txt'), path)

    def test_no_home_paths_or_names(self):
        home = re.compile(r'/Users/|/home/|' + re.escape(Path.home().name), re.IGNORECASE)
        for path in EXAMPLE.rglob('*'):
            if not path.is_file() or 'data' in path.relative_to(EXAMPLE).parts:
                continue
            if path.suffix in ('.md', '.py', '.txt', '.sha256'):
                self.assertIsNone(home.search(path.read_text(errors='replace')),
                                  '%s mentions a home path or a real name' % path)


@unittest.skipUnless(HAVE_NUMPY, 'numpy not installed')
class TestCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.check = load(CHECK, 'check')

    def test_refuses_a_wrong_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / 'Fig_2a_raw.txt'
            fake.write_bytes(b'1 2 3 4 5\n')
            problem = self.check.verify_file(fake, self.check.PINNED['Raw_data/Fig_2a_raw.txt'])
            self.assertIsNotNone(problem)
            self.assertIn('sha256', problem)

    def test_missing_file_is_refused(self):
        problem = self.check.verify_file('/nonexistent/file.txt', '0' * 64)
        self.assertEqual(problem, 'missing')

    def test_the_claim_is_checkable(self):
        """Positive control passes and the half signal fails: needs the fetched data."""
        if not (DATA / 'Raw_data/Fig_2a_raw.txt').is_file():
            self.skipTest('data not fetched (run fetch_data.py); no network in CI')
        check = self.check
        meta = check.read_meta()
        x, y, I, X, Y = check.load_raw('Fig_2a_raw.txt', meta)
        v_ex = meta['Fig_2a_raw.txt']['ex_uv'] * 1e-6
        i0 = int(__import__('numpy').argmin(__import__('numpy').abs(x[0, :])))
        gates = y[:, 0]
        orig = check.g_original(X, Y, v_ex, meta['Fig_2a_raw.txt']['rs_orig'])[:, i0]
        half = check.g_original(0.5 * X, 0.5 * Y, v_ex, meta['Fig_2a_raw.txt']['rs_orig'])[:, i0]
        self.assertTrue(check.plateau(orig, gates)['passes'])
        self.assertFalse(check.plateau(half, gates)['passes'])

    def test_the_recorded_output_matches(self):
        if not (DATA / 'Raw_data/Fig_2a_raw.txt').is_file():
            self.skipTest('data not fetched (run fetch_data.py); no network in CI')
        expected = (EXAMPLE / 'expected-out.txt').read_text()
        got = subprocess.run([sys.executable, str(CHECK)], capture_output=True,
                             text=True, check=True).stdout
        self.assertEqual(hashlib.sha256(got.encode()).hexdigest(),
                         hashlib.sha256(expected.encode()).hexdigest())


class TestGate(unittest.TestCase):
    """The CI comparison (rerun.py --compare) must fail on bad calibration data, and say why."""

    def test_gate_fails_on_a_wrong_series_resistance(self):
        expected = (EXAMPLE / 'expected-out.txt').read_text()
        bad = expected.replace('Rs_orig=17800 ohm', 'Rs_orig=9999 ohm')
        self.assertNotEqual(bad, expected, 'the recorded output no longer prints Rs_orig=17800')
        line = next(n for n, text in enumerate(expected.splitlines(), 1) if 'Rs_orig=' in text)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'bad-out.txt'
            out.write_text(bad)
            run = subprocess.run(
                [sys.executable, str(EXAMPLE / 'rerun.py'), '--compare', str(out)],
                capture_output=True, text=True)
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertIn('MISMATCH: line %d number 17800 -> 9999 beyond tolerance' % line,
                      run.stdout)


if __name__ == '__main__':
    unittest.main()
