"""v3 post-data algebraic NC-2/PC-1 controls for checks/paper-2605.19850 (CLAIMS.md v3).

Stdlib arithmetic runs everywhere (CI has no numpy/pandas): the paper window in
table5_powerlaw.csv is narrower than 1, so the recorded base k inside it cannot
stay inside after the +1 slope injection NC-2 applies. The data test needs
numpy/pandas/scipy/pyarrow and the fetched parquet; it skips when absent (CI).
"""
import csv
import importlib.util
import os
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECK_DIR = ROOT / "checks" / "paper-2605.19850"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


controls = load("starlink_controls", CHECK_DIR / "controls.py")

try:
    import numpy  # noqa: F401
    import pandas  # noqa: F401
    import scipy  # noqa: F401
    import pyarrow  # noqa: F401

    HAVE_DEPS = True
except ImportError:
    HAVE_DEPS = False

DATA_DIR = Path(os.environ.get("ASSAY_2605_DATA", CHECK_DIR / "data"))
HAVE_DATA = (DATA_DIR / "all_runs.parquet").is_file()


def paper_row():
    with open(CHECK_DIR / "paper-tables" / "table5_powerlaw.csv") as fh:
        rows = list(csv.DictReader(fh))
    return next(r for r in rows if r["shell"] == "550" and r["generation"] == "v1.x")


def recorded_base():
    """(k, (ci_lo, ci_hi)) for 550/v1.x hifi from the recorded check output."""
    text = (CHECK_DIR / "check-output.txt").read_text()
    m = re.search(r"550 v1\.x\s+hifi\s+n=\s*\d+\s+k ours ([0-9.]+).*?"
                  r"ourCI \[([0-9.]+), ([0-9.]+)\]", text)
    assert m, "recorded 550/v1.x hifi line not found in check-output.txt"
    return float(m.group(1)), (float(m.group(2)), float(m.group(3)))


class TestWindowArithmetic(unittest.TestCase):
    """The flip is forced by arithmetic on the recorded values alone."""

    def test_the_slope_injection_cannot_stay_in_the_window(self):
        row = paper_row()
        pk, lo, hi = float(row["hifi_k"]), float(row["hifi_k_lo"]), float(row["hifi_k_hi"])
        self.assertEqual((pk, lo, hi), (0.99, 0.95, 1.04))
        self.assertLess(hi - lo, 1)
        self.assertLess((hi + 0.005) - (lo - 0.005), 1)  # widened width 0.10 < 1
        k_base, ci_base = recorded_base()
        self.assertTrue(controls.in_paper_window(k_base, lo, hi))
        self.assertFalse(controls.in_paper_window(k_base + 1, lo, hi))
        self.assertTrue(controls.paper_point_in_ci(pk, ci_base))
        self.assertLess(ci_base[1] - ci_base[0], 1)  # shifted CI cannot contain pk
        self.assertFalse(controls.paper_point_in_ci(
            pk, (ci_base[0] + 1, ci_base[1] + 1)))
        self.assertTrue(controls.c2_verdict(k_base, ci_base, pk, lo, hi))
        self.assertFalse(controls.c2_verdict(
            k_base + 1, (ci_base[0] + 1, ci_base[1] + 1), pk, lo, hi))
        # Positive control: a constant shift changes nothing.
        self.assertTrue(controls.c2_verdict(k_base, ci_base, pk, lo, hi))

    def test_the_design_is_registered_in_claims(self):
        claims = (CHECK_DIR / "CLAIMS.md").read_text()
        for needle in ("NC-2", "PC-1", "y_pos = y + 1", "y_neg = y + x"):
            self.assertIn(needle, claims)


@unittest.skipUnless(HAVE_DEPS and HAVE_DATA,
                     "needs numpy/pandas/scipy/pyarrow and fetched data (not in CI)")
class TestControlIdentitiesOnData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.check = load("starlink_check_2605", CHECK_DIR / "check.py")
        import pandas as pd

        df = pd.read_parquet(DATA_DIR / "all_runs.parquet")
        pooled, _ = cls.check.pooled_frame(df)
        cls.sub, cls.x, cls.y = cls.check.hifi_cell(pooled)
        cls.sat = cls.sub.norad_id.to_numpy()
        row = paper_row()
        cls.pk = float(row["hifi_k"])
        cls.lo, cls.hi = float(row["hifi_k_lo"]), float(row["hifi_k_hi"])

    def test_scale_is_slope_neutral(self):
        k_base = self.check.fit_powerlaw(self.x, self.y)["k"]
        k_pos = self.check.fit_powerlaw(self.x, self.y + 1.0)["k"]
        self.assertLess(abs(k_pos - k_base), 1e-9)

    def test_slope_injection_flips(self):
        self.assertEqual(len(self.sub), 2623)
        k_base = self.check.fit_powerlaw(self.x, self.y)["k"]
        k_neg = self.check.fit_powerlaw(self.x, self.y + self.x)["k"]
        self.assertLess(abs(k_neg - (k_base + 1)), 1e-9)
        bs_base = self.check.bootstrap(self.x, self.y, self.sat)
        bs_pos = self.check.bootstrap(self.x, self.y + 1.0, self.sat)
        bs_neg = self.check.bootstrap(self.x, self.y + self.x, self.sat)
        self.assertLess(abs(bs_pos["k"][0] - bs_base["k"][0]), 1e-9)
        self.assertLess(abs(bs_pos["k"][1] - bs_base["k"][1]), 1e-9)
        self.assertLess(abs(bs_neg["k"][0] - (bs_base["k"][0] + 1)), 1e-9)
        self.assertLess(abs(bs_neg["k"][1] - (bs_base["k"][1] + 1)), 1e-9)
        self.assertTrue(controls.c2_verdict(
            k_base, bs_base["k"], self.pk, self.lo, self.hi))
        self.assertTrue(controls.c2_verdict(
            self.check.fit_powerlaw(self.x, self.y + 1.0)["k"], bs_pos["k"],
            self.pk, self.lo, self.hi))
        self.assertFalse(controls.c2_verdict(
            k_neg, bs_neg["k"], self.pk, self.lo, self.hi))


if __name__ == "__main__":
    unittest.main()
