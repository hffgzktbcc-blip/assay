"""Tests for checks/paper-firas-1996 (the COBE/FIRAS CMB monopole spectrum check).

The shape and scaling tests are pure arithmetic and run everywhere. Tests that
read the fetched spectrum skip when it is absent (CI has no data and no network).
"""
import importlib.util
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECK_DIR = ROOT / "checks" / "paper-firas-1996"
DATA = CHECK_DIR / "data" / "firas_monopole_spec_v1.txt"
FETCH = CHECK_DIR / "fetch_data.py"
CHECK = CHECK_DIR / "check.py"

NUM = re.compile(r"[-+]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?")


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def same_output(expected, got, rel=1e-9, abs_=1e-12):
    """True if the two texts agree word for word and number within tolerance."""
    exp_lines, got_lines = expected.splitlines(), got.splitlines()
    if len(exp_lines) != len(got_lines):
        return False
    for exp, got_line in zip(exp_lines, got_lines):
        exp_text, got_text = NUM.split(exp), NUM.split(got_line)
        if exp_text != got_text:
            return False
        exp_nums = [float(m) for m in NUM.findall(exp)]
        got_nums = [float(m) for m in NUM.findall(got_line)]
        for a, b in zip(exp_nums, got_nums):
            if abs(a - b) > max(abs_, rel * max(abs(a), abs(b))):
                return False
    return True


class TestPins(unittest.TestCase):
    def setUp(self):
        self.fetch = load(FETCH, "firas_fetch_data")
        self.check = load(CHECK, "firas_check")

    def test_every_pin_is_a_full_sha256(self):
        self.assertRegex(self.fetch.SHA256, r"^[0-9a-f]{64}$")
        for name, pin in self.check.PINNED.items():
            self.assertRegex(pin, r"^[0-9a-f]{64}$", name)
            self.assertEqual(pin, self.fetch.SHA256, name)

    def test_fetch_refuses_wrong_bytes(self):
        self.assertIsNotNone(self.fetch.verify(b"not the spectrum"))
        # a truncated but correctly sized blob must fail on the hash, not the size
        self.assertIsNotNone(self.fetch.verify(b"\0" * self.fetch.SIZE))

    def test_data_is_git_ignored(self):
        self.assertIn("checks/paper-firas-1996/data/", (ROOT / ".gitignore").read_text())

    def test_the_rule_is_registered_in_claims(self):
        claims = (CHECK_DIR / "CLAIMS.md").read_text()
        for needle in ("0.005", "PC-1", "NC-1", "B(a*nu, a*T) = a^3"):
            self.assertIn(needle, claims)

    def test_no_home_paths_or_names(self):
        home = re.compile(r"/Users/|/home/|" + re.escape(Path.home().name), re.IGNORECASE)
        for path in CHECK_DIR.rglob("*"):
            if not path.is_file() or "data" in path.relative_to(CHECK_DIR).parts:
                continue
            if path.suffix in (".md", ".py", ".txt"):
                self.assertIsNone(home.search(path.read_text(errors="replace")),
                                  "%s mentions a home path or a real name" % path)


class TestCheckArithmetic(unittest.TestCase):
    """The estimator's exact properties, on synthetic spectra only."""

    @classmethod
    def setUpClass(cls):
        cls.check = load(CHECK, "firas_check_math")

    def test_blackbody_scaling_identity(self):
        """B(a*nu, a*T) = a^3*B(nu, T): the identity the controls rest on."""
        for nu in (1e11, 3e11, 6e11):
            for T in (2.725, 5.0):
                for a in (1.1, 10.0):
                    lhs = self.check.planck(a * nu, a * T)
                    rhs = a ** 3 * self.check.planck(nu, T)
                    self.assertLess(abs(lhs - rhs) / rhs, 1e-12)

    def test_a_blackbody_at_another_temperature_fails_the_rule(self):
        """The pre-registered rule is falsifiable: a 2.9 K blackbody must fail C1."""
        nu = [1e11 + 1e10 * k for k in range(50)]
        sigma = [3e-21] * len(nu)
        for T in (2.725, 2.9):
            I = [self.check.planck(v, T) for v in nu]
            fit, _, _, _, _, _ = self.check.fit_temperature(nu, I, sigma)
            self.assertLess(abs(fit - T), 1e-4)
        I = [self.check.planck(v, 2.9) for v in nu]
        fit = self.check.fit_temperature(nu, I, sigma)[0]
        self.assertFalse(self.check.verdict(fit, self.check.T_PAPER, self.check.T_TOL))

    def test_refuses_a_wrong_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "firas_monopole_spec_v1.txt"
            fake.write_bytes(b"1 2 3 4\n")
            problem = self.check.verify_file(
                fake, self.check.PINNED["firas_monopole_spec_v1.txt"])
            self.assertIsNotNone(problem)
            self.assertIn("sha256", problem)

    def test_missing_file_is_refused(self):
        self.assertEqual(self.check.verify_file("/nonexistent/file.txt", "0" * 64), "missing")


@unittest.skipUnless(DATA.is_file(), "data not fetched (run fetch_data.py); no network in CI")
class TestCheckOnData(unittest.TestCase):
    def test_recorded_output_matches(self):
        expected = (CHECK_DIR / "expected-out.txt").read_text()
        got = subprocess.run([sys.executable, str(CHECK)], capture_output=True,
                             text=True, check=True).stdout
        self.assertTrue(same_output(expected, got),
                        "check.py output differs from expected-out.txt:\n" + got)

    def test_control_flips(self):
        run = subprocess.run([sys.executable, str(CHECK), "--control"],
                             capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("CONTROL: FLIP OK", run.stdout)


if __name__ == "__main__":
    unittest.main()
