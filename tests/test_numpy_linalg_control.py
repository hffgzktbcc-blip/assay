"""Must-fail control for checks/numpy-linalg on the host interpreter.

The shipped check is a machine check only: numpy_linalg.py with a fixed
seed must print the same stdout bytes on the Docker arm64 and ounce-core
Tier-4 targets. These tests exercise control.py on the host interpreter:
the shipped script matches itself, and a known-wrong seed (12345 -> 12346)
must make assay.cli.compare report NO MATCH. No emulator target is run and
no science claim is made.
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
CHECK_DIR = ROOT / "checks" / "numpy-linalg"
SCRIPT = CHECK_DIR / "numpy_linalg.py"


def _load_control():
    spec = importlib.util.spec_from_file_location("numpy_linalg_control",
                                                  CHECK_DIR / "control.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestNumpyLinalgControl(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        probe = subprocess.run([sys.executable, "-c", "import numpy"],
                               capture_output=True)
        if probe.returncode != 0:
            raise unittest.SkipTest(f"numpy not available to {sys.executable}")
        cls.control = _load_control()

    def test_control_flips_on_known_wrong_seed(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = self.control.run_control()
        out = buf.getvalue()
        self.assertEqual(rc, 0, out)
        self.assertIn("positive control (shipped vs shipped): MATCH", out)
        self.assertIn("must-fail control (shipped vs known-wrong input): NO MATCH", out)
        self.assertIn("CONTROL: FLIP OK", out)

    def test_identical_wrong_script_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            same = Path(d) / "same.py"
            same.write_bytes(SCRIPT.read_bytes())
            buf = io.StringIO()
            err = io.StringIO()
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
                rc = self.control.run_control(wrong_script=same)
        self.assertEqual(rc, 2)
        self.assertIn("REFUSED", err.getvalue())


if __name__ == "__main__":
    unittest.main()
