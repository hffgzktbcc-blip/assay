"""Machine pass control for checks/2202.03401-fit on its real pinned input.

No assay check prints a science PASS: fit_guest.py prints fit numbers, and
its check.json limits it to a machine check (same stdout across targets,
no paper number tested). This control is only that narrow claim, on the
host interpreter: the shipped script on the shipped pinned data (fetched
by the shipped fetch_input.py, 864-row XO-3 TESS window) runs clean and
reproduces byte-identical stdout, while a changed input does not satisfy
the pinned-input line. It does not run the shipped docker/ounce-core
targets and makes no science claim.
"""
import hashlib
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECK_DIR = ROOT / "checks" / "2202.03401-fit"
SCRIPT = CHECK_DIR / "fit_guest.py"


def load_fetch():
    spec = importlib.util.spec_from_file_location("fetch_input", CHECK_DIR / "fetch_input.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def fields(stdout: bytes) -> dict:
    return dict(line.split("=", 1) for line in stdout.decode().splitlines() if "=" in line)


class TestFitPassControl(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Probe the way run_fit invokes the interpreter (no -I: host numpy
        # may live in user site-packages, which -I would hide).
        probe = subprocess.run([sys.executable, "-c", "import numpy, scipy"],
                               capture_output=True)
        if probe.returncode != 0:
            raise unittest.SkipTest(f"numpy/scipy not available to {sys.executable}")
        cls.fetch = load_fetch()
        cls.tmp = tempfile.TemporaryDirectory()
        cls.csv = Path(cls.tmp.name) / "fit_window.csv"
        cls.fetch.DEST = cls.csv
        try:
            rc = cls.fetch.main()  # pinned download; refuses wrong bytes
        except OSError as e:
            cls.tmp.cleanup()
            raise unittest.SkipTest(f"could not fetch pinned real input: {e}")
        if rc != 0:
            cls.tmp.cleanup()
            raise AssertionError("fetch_input.py refused the pinned download")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_fit(self, csv_path: Path) -> bytes:
        proc = subprocess.run([sys.executable, str(SCRIPT), str(csv_path)],
                              capture_output=True, timeout=180)
        self.assertEqual(proc.returncode, 0, proc.stderr.decode(errors="replace"))
        return proc.stdout

    def test_real_pinned_input_reproduces(self):
        data = self.csv.read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), self.fetch.SHA256)
        rows = len(data.decode().splitlines()) - 1  # header excluded
        self.assertEqual(rows, 864)  # window size named in check.json
        first = self.run_fit(self.csv)
        second = self.run_fit(self.csv)
        self.assertEqual(first, second)  # machine check: same stdout bytes
        got = fields(first)
        self.assertEqual(got["input_sha256"], self.fetch.SHA256)
        self.assertEqual(got["input_rows"], str(rows))

    def test_changed_input_does_not_pass(self):
        lines = self.csv.read_text().splitlines()
        t, flux = lines[1].split(",")
        lines[1] = f"{t},{float(flux) * 1.01:.15e}"
        changed = Path(self.tmp.name) / "fit_window_changed.csv"
        changed.write_text("\n".join(lines) + "\n")
        self.assertNotEqual(hashlib.sha256(changed.read_bytes()).hexdigest(),
                            self.fetch.SHA256)
        got = fields(self.run_fit(changed))
        self.assertNotEqual(got["input_sha256"], self.fetch.SHA256)

    def test_control_flips_on_known_wrong_input(self):
        """Must-fail control: the receipt comparison must reject a known-wrong input."""
        import contextlib
        import io
        spec = importlib.util.spec_from_file_location("fit_control", CHECK_DIR / "control.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod.PINNED = self.csv
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = mod.run_control()
        out = buf.getvalue()
        self.assertEqual(rc, 0, out)
        self.assertIn("positive control (pinned vs pinned): MATCH", out)
        self.assertIn("must-fail control (pinned vs known-wrong input): NO MATCH", out)
        self.assertIn("CONTROL: FLIP OK", out)

    def test_control_fails_when_only_the_fingerprint_changes(self):
        """A changed input file with identical fit numbers must NOT flip the control.

        The comparison leaves out the input_sha256 line, so only a moved
        fitted value counts. Here the header text changes (so the file hash
        differs) while every data row is identical: the control must report
        FLIP FAILED and exit 1.
        """
        import contextlib
        import io
        lines = self.csv.read_text().splitlines()
        self.assertEqual(len(lines), 865)  # header + 864 rows
        lines[0] = lines[0] + " - header text changed, data rows identical"
        fp_csv = Path(self.tmp.name) / "fit_window_fingerprint_only.csv"
        fp_csv.write_text("\n".join(lines) + "\n")
        pinned_got = fields(self.run_fit(self.csv))
        fp_got = fields(self.run_fit(fp_csv))
        self.assertNotEqual(fp_got["input_sha256"], self.fetch.SHA256)
        for key in ("t0_btjd", "t0_err", "depth", "t14", "tau", "base", "slope", "rms", "chi2"):
            self.assertEqual(fp_got[key], pinned_got[key], key)

        spec = importlib.util.spec_from_file_location("fit_control", CHECK_DIR / "control.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod.PINNED = self.csv
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = mod.run_control(wrong_csv=fp_csv)
        out = buf.getvalue()
        self.assertEqual(rc, 1, out)
        self.assertIn("positive control (pinned vs pinned): MATCH", out)
        self.assertIn("must-fail control (pinned vs known-wrong input): MATCH", out)
        self.assertIn("CONTROL: FLIP FAILED", out)


if __name__ == "__main__":
    unittest.main()
