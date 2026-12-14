"""Tests for examples/s42496/rerun.py: structured comparison of a rerun output.

Run from the repository root:  python3 -m unittest discover -s tests
"""
import contextlib
import io
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / 'examples' / 's42496'
RERUN = EXAMPLE / 'rerun.py'
sys.path.insert(0, str(EXAMPLE))
import rerun  # noqa: E402


def report(expected, got):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        result = rerun.report(expected, got)
    return result, buf.getvalue()


class StructuredComparison(unittest.TestCase):
    def setUp(self):
        self.text = rerun.EXPECTED_OUT.read_text()

    def first_row(self):
        return next(line for line in self.text.splitlines()
                    if 'P=' in line and 'D=' in line and 'miss=' in line)

    def perturbed_row(self, factor):
        row = self.first_row()
        match = next(m for m in rerun.NUMBER.finditer(row)
                     if '.' in m.group() and float(m.group()) != 0)
        value = float(match.group())
        tail = row[:match.start()] + '%.15g' % (value * factor) + row[match.end():]
        return row, tail

    def test_identical_output_matches(self):
        result, out = report(self.text, self.text)
        self.assertEqual(result['verdict'], 'MATCH')
        self.assertEqual(rerun.exit_code(result), 0)
        self.assertIn('MATCH', out)

    def test_float_tail_only_is_same_verdict_not_failure(self):
        row, tail = self.perturbed_row(1 + 1e-6)
        result, out = report(self.text, self.text.replace(row, tail, 1))
        self.assertEqual(result['verdict'], 'TAILS')
        self.assertEqual(rerun.exit_code(result), 0)
        self.assertIn('SAME VERDICT, NUMERIC TAILS DIFFER (1 number', out)
        # the full lines and the changed number are shown, not hidden
        self.assertIn(row, out)
        self.assertIn(tail, out)

    def test_float_tail_within_tolerance_matches(self):
        row, tail = self.perturbed_row(1 + 1e-12)
        result, out = report(self.text, self.text.replace(row, tail, 1))
        self.assertEqual(result['verdict'], 'MATCH')
        self.assertEqual(rerun.exit_code(result), 0)
        self.assertIn('within the 1e-09 tolerance', out)

    def test_large_numeric_difference_is_reported_not_hidden(self):
        got = self.text.replace('P= 27.19', 'P= 99.99', 1)
        result, out = report(self.text, got)
        self.assertEqual(result['verdict'], 'TAILS')
        self.assertEqual(rerun.exit_code(result), 0)
        self.assertIn('warning: not a last-digit tail', out)
        self.assertIn('27.19 -> 99.99', out)

    def test_real_text_difference_fails(self):
        got = self.text.replace('thrust=mirror', 'thrust=constant', 1)
        result, out = report(self.text, got)
        self.assertEqual(result['verdict'], 'MISMATCH')
        self.assertEqual(rerun.exit_code(result), 1)
        self.assertIn('MISMATCH', out)
        self.assertIn('first difference at column', out)

    def test_line_count_difference_fails(self):
        result, out = report('a\nb\n', 'a\n')
        self.assertEqual(result['verdict'], 'MISMATCH')
        self.assertEqual(rerun.exit_code(result), 1)
        self.assertIn('line count differs', out)

    def test_diff_shows_the_whole_line(self):
        prefix = 'x' * 150
        expected = prefix + ' alpha'
        got = prefix + ' beta'
        result, out = report(expected, got)
        self.assertEqual(result['verdict'], 'MISMATCH')
        self.assertIn(expected, out)
        self.assertIn(got, out)

    def test_missing_file(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = rerun.compare(EXAMPLE / 'no-such-output.txt')
        self.assertEqual(code, 1)
        self.assertIn('does not exist', buf.getvalue())

    def test_compare_without_argument(self):
        proc = subprocess.run([sys.executable, str(RERUN), '--compare'],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        self.assertEqual(proc.returncode, 1)
        self.assertIn('--compare needs an output file', proc.stderr)

    def test_compare_recorded_output_passes(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = rerun.compare(rerun.EXPECTED_OUT)
        self.assertEqual(code, 0, buf.getvalue())
        self.assertIn('strict: MATCH', buf.getvalue())

    def test_control_has_a_passing_and_a_failing_case(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = rerun.control()
        self.assertEqual(code, 0, buf.getvalue())
        out = buf.getvalue()
        self.assertIn('known-good row', out)
        self.assertIn('float tail', out)
        self.assertIn('SAME VERDICT, NUMERIC TAILS DIFFER', out)
        self.assertIn('changed text', out)
        self.assertIn('MISMATCH', out)
        self.assertIn('all cases behaved as expected', out)


if __name__ == '__main__':
    unittest.main()
