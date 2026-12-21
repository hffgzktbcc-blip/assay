"""Must-fail control for checks/scipy-opt on the host interpreter.

The shipped check is a machine check only: scipy_opt.py must print the same
stdout bytes on the Docker arm64 and ounce-core Tier-4 targets. These tests
exercise control.py on the host interpreter: the shipped script matches
itself, and a known-wrong copy (Rosenbrock coefficient 10 -> 10.1) must make
assay.cli.compare report NO MATCH. No emulator target is run and no science
claim is made.
"""
import contextlib
import importlib.util
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECK_DIR = ROOT / "checks" / "scipy-opt"
SCRIPT = CHECK_DIR / "scipy_opt.py"


def _load_control():
    spec = importlib.util.spec_from_file_location("scipy_opt_control",
                                                  CHECK_DIR / "control.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestScipyOptControl(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        probe = subprocess.run([sys.executable, "-c", "import numpy, scipy"],
                               capture_output=True)
        if probe.returncode != 0:
            raise unittest.SkipTest(f"numpy/scipy not available to {sys.executable}")
        cls.control = _load_control()

    def test_control_flips_on_known_wrong_function(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = self.control.run_control()
        out = buf.getvalue()
        self.assertEqual(rc, 0, out)
        self.assertIn("positive control (shipped vs shipped): MATCH", out)
        self.assertIn("must-fail control (shipped vs known-wrong function): NO MATCH", out)
        self.assertIn("CONTROL: FLIP OK", out)

    def test_identical_wrong_script_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            same = Path(d) / "same.py"
            same.write_bytes(SCRIPT.read_bytes())
            with contextlib.redirect_stderr(io.StringIO()):
                rc = self.control.run_control(wrong_script=same)
            self.assertEqual(rc, 2)


if __name__ == "__main__":
    unittest.main()
