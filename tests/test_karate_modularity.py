"""Tests for checks/paper-karate-2006 (karate club modularity, Newman 2006).

The shape and identity tests are pure arithmetic and run everywhere. Tests that
read the fetched network skip when it is absent (CI has no data and no network).
"""
import importlib.util
import re
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECK_DIR = ROOT / "checks" / "paper-karate-2006"
DATA = CHECK_DIR / "data" / "karate.gml"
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


def path_graph(n=4):
    A = [[0] * n for _ in range(n)]
    for i in range(n - 1):
        A[i][i + 1] = A[i + 1][i] = 1
    return A


class TestPins(unittest.TestCase):
    def setUp(self):
        self.fetch = load(FETCH, "karate_fetch_data")
        self.check = load(CHECK, "karate_check")

    def test_every_pin_is_a_full_sha256(self):
        self.assertRegex(self.fetch.ZIP_SHA256, r"^[0-9a-f]{64}$")
        self.assertRegex(self.fetch.GML_SHA256, r"^[0-9a-f]{64}$")
        for name, pin in self.check.PINNED.items():
            self.assertRegex(pin, r"^[0-9a-f]{64}$", name)
        self.assertEqual(self.check.PINNED["karate.gml"], self.fetch.GML_SHA256)

    def test_fetch_refuses_wrong_bytes(self):
        self.assertIsNotNone(self.fetch.verify(b"not the network"))
        # a truncated but correctly sized blob must fail on the hash, not the size
        self.assertIsNotNone(self.fetch.verify(b"\0" * self.fetch.ZIP_SIZE))

    def test_fetch_refuses_a_zip_with_the_wrong_gml(self):
        self.assertIsNotNone(self.fetch.verify_gml(b"not the network"))
        self.assertIsNotNone(self.fetch.verify_gml(b"\0" * self.fetch.GML_SIZE))

    def test_data_is_git_ignored(self):
        self.assertIn("checks/paper-karate-2006/data/", (ROOT / ".gitignore").read_text())

    def test_the_rule_is_registered_in_claims(self):
        claims = (CHECK_DIR / "CLAIMS.md").read_text()
        for needle in ("0.419", "0.0005", "PC-1", "NC-1"):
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
    """The computation's exact properties, on synthetic graphs only."""

    @classmethod
    def setUpClass(cls):
        cls.check = load(CHECK, "karate_check_math")

    def test_one_community_has_zero_modularity(self):
        A = path_graph()
        degrees = [sum(row) for row in A]
        self.assertEqual(self.check.modularity_exact(A, degrees, 3, [list(range(4))]), 0)

    def test_a_hand_computed_partition(self):
        """The 4-node path split in half: 2 * (1/3 - (3/6)^2) = 1/6."""
        A = path_graph()
        degrees = [sum(row) for row in A]
        self.assertEqual(self.check.modularity_exact(A, degrees, 3, [[0, 1], [2, 3]]),
                         Fraction(1, 6))

    def test_modularity_is_invariant_under_relabeling(self):
        """It is a sum over unordered pairs: a permutation only reorders it."""
        A = path_graph(6)
        A[0][5] = A[5][0] = 1
        degrees = [sum(row) for row in A]
        groups = [[0, 2, 4], [1, 3, 5]]
        base = self.check.modularity_exact(A, degrees, sum(degrees) // 2, groups)
        perm = [3, 5, 0, 2, 4, 1]
        A2 = [[A[perm[i]][perm[j]] for j in range(6)] for i in range(6)]
        d2 = [degrees[perm[i]] for i in range(6)]
        groups2 = [[perm.index(v) for v in g] for g in groups]
        self.assertEqual(self.check.modularity_exact(A2, d2, sum(d2) // 2, groups2), base)

    def test_modularity_is_invariant_under_edge_scaling(self):
        """A -> cA, k -> ck, m -> cm leaves l/m and (d/2m)^2 unchanged."""
        A = path_graph(6)
        degrees = [sum(row) for row in A]
        groups = [[0, 1, 2], [3, 4, 5]]
        base = self.check.modularity_exact(A, degrees, sum(degrees) // 2, groups)
        A10 = [[10 * x for x in row] for row in A]
        d10 = [10 * x for x in degrees]
        self.assertEqual(self.check.modularity_exact(A10, d10, sum(d10) // 2, groups), base)

    def test_leading_eigenvector_of_a_known_matrix(self):
        """[[2, 1], [1, 2]] has eigenvalues 3 and 1; the leading vector is (1,1)/sqrt(2)."""
        beta, u = self.check.leading_eigenvector([[2.0, 1.0], [1.0, 2.0]])
        self.assertLess(abs(beta - 3.0), 1e-12)
        for i in range(2):
            residual = 2.0 * u[i] + u[1 - i] - beta * u[i]
            self.assertLess(abs(residual), 1e-12)
        self.assertLess(abs(sum(x * x for x in u) - 1.0), 1e-12)

    def test_refine_never_lowers_the_modularity(self):
        A = path_graph(6)
        degrees = [sum(row) for row in A]
        B = self.check.modularity_matrix(A, degrees, sum(degrees) // 2, list(range(6)))
        s = [1, -1, 1, -1, 1, -1]
        best, q = self.check.refine(B, s)
        self.assertGreaterEqual(q, self.check.q_of(B, s) - 1e-12)
        self.assertGreaterEqual(self.check.q_of(B, best), q - 1e-12)

    def test_complete_graph_is_indivisible(self):
        """K5: B has leading eigenvalue 0, so the algorithm stops with Q = 0."""
        A = [[0 if i == j else 1 for j in range(5)] for i in range(5)]
        Q, groups, steps = self.check.algorithm(A, [4] * 5, 10)
        self.assertEqual(Q, 0)
        self.assertEqual(len(groups), 1)
        self.assertEqual(len(steps), 1)

    def test_the_shuffle_preserves_degrees_and_is_deterministic(self):
        A = path_graph(6)
        A[0][5] = A[5][0] = 1
        degrees = [sum(row) for row in A]
        one = self.check.shuffle_edges(A, 20, 7)
        two = self.check.shuffle_edges(A, 20, 7)
        self.assertEqual(one, two)
        self.assertEqual([sum(row) for row in one], degrees)
        self.assertEqual(sum(sum(row) for row in one), sum(sum(row) for row in A))

    def test_the_rule_is_falsifiable(self):
        rule = self.check.in_rule
        self.assertTrue(rule(Fraction(49, 117)))
        self.assertFalse(rule(Fraction(1, 3)))
        self.assertFalse(rule(Fraction(1, 2)))

    def test_refuses_a_wrong_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "karate.gml"
            fake.write_bytes(b"graph []\n")
            problem = self.check.verify_file(fake, self.check.PINNED["karate.gml"])
            self.assertIsNotNone(problem)
            self.assertIn("sha256", problem)

    def test_missing_file_is_refused(self):
        self.assertEqual(self.check.verify_file("/nonexistent/file.gml", "0" * 64), "missing")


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
