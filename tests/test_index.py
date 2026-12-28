"""Tests for the checks index (assay list): assay/index.py.

Every case builds a small temporary repository, so the tests do not depend on
which checks happen to be in this one.
"""
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from assay.cli import main
from assay.index import check_lines, verdict


def write(root, rel, text):
    path = Path(root) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def fields(line):
    return [part.strip() for part in line.split(" | ")]

from assay.index import _classify


class TestVerdict(unittest.TestCase):
    def test_a_bold_verdict_line(self):
        self.assertEqual(verdict("**Verdict: could not check.** Missing inputs."),
                         "could not check")

    def test_does_not_reproduce_is_not_reproduced(self):
        self.assertEqual(
            verdict("**Verdict: does not reproduce under any reading we tried.**"),
            "not reproduced")

    def test_reproduced_is_match(self):
        self.assertEqual(
            verdict("## Verdict\n\n**The printed table is reproduced under the paper's rule.**\n"),
            "match")

    def test_a_verdict_heading_is_read_from_its_first_line(self):
        self.assertEqual(
            verdict("## Verdict\n\n**The printed plateau is not reproduced.**\n"
                    "Later rows may say reproduced.\n"),
            "not reproduced")

    def test_a_multiline_verdict_statement(self):
        text = ("VERDICT: the paper's algorithm gives\n"
                "         Q = 0.418803, which reproduces Table I's 0.419.\n"
                "Scope: one table entry only.\n")
        self.assertEqual(verdict(text), "match")

    def test_a_summary_count_line(self):
        self.assertEqual(verdict("  PASS 11, FAIL 1, could_not_check 1 / 13\n"),
                         "not reproduced")
        self.assertEqual(verdict("  PASS 3, FAIL 0, could_not_check 2 / 5\n"),
                         "could not check")
        self.assertEqual(verdict("  PASS 34, FAIL 0, MISSING 0 / 34\n"), "match")

    def test_a_section_summary_is_not_an_overall_verdict(self):
        self.assertIsNone(verdict("  summary: PASS 34, FAIL 0, MISSING 0 / 34\n"))

    def test_a_negated_positive_is_never_a_match(self):
        # Each of these states a failure. Before 28 Dec 2026 every one was
        # listed as "match", because a positive word anywhere won.
        for statement in ("does not match", "did not match the paper",
                          "is inconsistent with the paper", "fails to reproduce Table 2",
                          "cannot be reproduced", "disagrees with the paper",
                          "not matched", "no longer matches the release",
                          "does not agree with Table 3", "is not consistent with 2.725 K",
                          "not reproducible from the released data", "irreproducible",
                          "discrepancy_found", "a mismatch in row 3"):
            with self.subTest(statement=statement):
                self.assertEqual(verdict(f"**Verdict: {statement}.**"), "not reproduced")
                self.assertEqual(verdict(f"VERDICT: {statement}.\n"), "not reproduced")

    def test_a_qualified_positive_is_no_verdict(self):
        for statement in ("partially reproduced", "mostly consistent with the paper",
                          "reproduces Table 2, but not Table 3",
                          "matches Table 2 except row 4",
                          "reproduces the mean, though no control flipped"):
            with self.subTest(statement=statement):
                self.assertIsNone(verdict(f"**Verdict: {statement}.**"))

    def test_a_later_clause_about_controls_does_not_change_the_verdict(self):
        text = ("VERDICT: the algorithm gives Q = 0.418803, which reproduces Table I;\n"
                "         a degree-preserving shuffle does not.\n")
        self.assertEqual(verdict(text), "match")

    def test_schema_words(self):
        self.assertEqual(verdict("**Verdict: numbers_reproduced.**"), "match")
        self.assertEqual(verdict("**Verdict: discrepancy_found.**"), "not reproduced")
        self.assertIsNone(verdict("**Verdict: undetermined.**"))

    def test_no_verdict_is_not_guessed(self):
        self.assertIsNone(verdict("MATCH\none row passed\n"))
        self.assertIsNone(verdict(""))


class TestCheckLines(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "checks").mkdir()
        (self.root / "examples").mkdir()

    def tearDown(self):
        self._tmp.cleanup()

    def test_empty_repo(self):
        self.assertEqual(check_lines(self.root), [])
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["list", "--root", str(self.root)]), 0)
        self.assertEqual(out.getvalue(), "")

    def test_a_check_with_a_receipt(self):
        write(self.root, "checks/my-check/RECEIPT.md",
              "# Receipt: the thing\n\n**Verdict: could not check.** No data.\n")
        lines = check_lines(self.root)
        self.assertEqual(len(lines), 1)
        name, domain, what, stated, receipt = fields(lines[0])
        self.assertEqual((name, domain, stated), ("my-check", "paper", "could not check"))
        self.assertEqual(what, "the thing")
        self.assertEqual(receipt, "checks/my-check/RECEIPT.md")

    def test_a_check_without_a_receipt(self):
        write(self.root, "checks/my-check/check.json",
              '{"id": "my-check", "description": "what it does", "script": "check.py",'
              ' "targets": {}}')
        (self.root / "checks" / "my-check" / "check.py").write_text("")
        line = check_lines(self.root)[0]
        name, domain, what, stated = fields(line)
        self.assertEqual((name, domain, what, stated),
                         ("my-check", "runner", "what it does", "no receipt"))

    def test_a_receipt_with_no_overall_verdict_says_so(self):
        write(self.root, "examples/an-example/RECEIPT.md",
              "# Receipt: an example\n\nMATCH for one target.\n")
        name, domain, what, stated, receipt = fields(check_lines(self.root)[0])
        self.assertEqual((name, domain, stated),
                         ("an-example", "example", "no verdict"))
        self.assertEqual(receipt, "examples/an-example/RECEIPT.md")

    def test_the_receipt_priority_and_the_recorded_output(self):
        write(self.root, "checks/c/expected-out.txt", "VERDICT: it reproduces the paper.\n")
        self.assertEqual(fields(check_lines(self.root)[0])[3], "match")
        write(self.root, "checks/c/check-output.txt", "no verdict here\n")
        self.assertEqual(fields(check_lines(self.root)[0])[3], "no verdict")

    def test_a_folder_with_no_recorded_check_is_skipped(self):
        write(self.root, "checks/notes/notes.txt", "scratch\n")
        self.assertEqual(check_lines(self.root), [])

    def test_lines_are_sorted_by_name(self):
        write(self.root, "checks/zeta/RECEIPT.md", "**Verdict: could not check.**\n")
        write(self.root, "checks/alpha/RECEIPT.md", "**Verdict: match.**\n")
        self.assertEqual([fields(line)[0] for line in check_lines(self.root)],
                         ["alpha", "zeta"])


class TestFailureWordings(unittest.TestCase):
    def test_failures_without_a_plain_negator_are_not_matches(self):
        for statement in ("failure to reproduce the paper's value",
                          "reproduction failure",
                          "the attempt to reproduce was unsuccessful",
                          "reproduction was impossible",
                          "0 of 5 values match",
                          "0/5 rows match",
                          "none of the values match",
                          "zero rows match",
                          "reproduced only after tuning the threshold"):
            with self.subTest(statement):
                self.assertNotEqual(_classify(statement), "match")

    def test_a_full_count_is_still_a_match(self):
        for statement in ("10 of 10 values match", "5/5 rows match"):
            with self.subTest(statement):
                self.assertEqual(_classify(statement), "match")


class TestOnlyListedPhrasingsMatch(unittest.TestCase):
    def test_unlisted_positive_wordings_are_not_matches(self):
        for statement in ("hardly reproduces the paper", "scarcely matches",
                          "barely consistent with",
                          "reproduces the figure; the headline number does not",
                          "matches after correcting the data by hand",
                          "match; the headline number is wrong",
                          "**Reproduced.** Not in the second run",
                          "**Reproduced.** The value is wrong",
                          "the value is wrong, q = 1.0, which reproduces table i",
                          "the data were faked to give q = 0.4, which reproduces table i",
                          "t = 9 k, consistent with the paper's 2.7 k",
                          "0 of 0 rows match"):
            with self.subTest(statement):
                self.assertNotEqual(_classify(statement), "match")


class TestThisRepository(unittest.TestCase):
    """The verdicts this repository's receipts state today, pinned.

    A change to the classifier that moves any of these fails here, so a
    receipt is never relisted by accident. Update the table only together
    with the receipt it names.
    """

    EXPECTED = {
        "palmer-penguin-sdi": "match",
        "paper-2605.19850": "could not check",
        "paper-2610.19328": "no verdict",
        "paper-firas-1996": "match",
        "paper-karate-2006": "match",
        "pasqal-rydberg": "no verdict",
        "retracted-majorana": "not reproduced",
        "s42496": "not reproduced",
        "s42496-v2": "could not check",
    }

    def test_recorded_verdicts(self):
        seen = {}
        for line in check_lines(ROOT):
            parts = fields(line)
            if len(parts) == 5:
                seen[parts[0]] = parts[3]
        self.assertEqual(seen, self.EXPECTED)


if __name__ == "__main__":
    unittest.main()
