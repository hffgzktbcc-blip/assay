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
        row, tail = self.perturbed_row(1 + 1e-12)
        result, out = report(self.text, self.text.replace(row, tail, 1))
        self.assertEqual(result['verdict'], 'TAILS')
        self.assertEqual(rerun.exit_code(result), 0)
        self.assertIn('SAME VERDICT, NUMERIC TAILS DIFFER (1 number', out)
        # the full lines and the changed number are shown, not hidden
        self.assertIn(row, out)
        self.assertIn(tail, out)

    def test_large_numeric_change_fails(self):
        # same text, one value 50% larger: a real numeric regression must not pass
        got = self.text.replace('P= 27.19', 'P= 40.785', 1)
        result, out = report(self.text, got)
        self.assertEqual(result['verdict'], 'MISMATCH')
        self.assertEqual(rerun.exit_code(result), 1)
        self.assertIn('1 number beyond the 1e-09 tolerance', out)
        self.assertIn('largest relative difference', out)
        line = next(l for l in self.text.splitlines() if 'P= 27.19' in l)
        self.assertIn(line, out)  # full line context
        self.assertIn('27.19 -> 40.785', out)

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


class VerdictComparison(unittest.TestCase):
    """--verdicts gates CI and the default rerun: words exact, numbers bounded."""

    def setUp(self):
        self.text = rerun.EXPECTED_OUT.read_text()

    def verdicts_of(self, text):
        return rerun.verdicts(text)

    def compare_verdicts(self, got_text):
        import tempfile
        with tempfile.NamedTemporaryFile('w', suffix='.txt', delete=False) as fh:
            fh.write(got_text)
            path = fh.name
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = rerun.compare_verdicts(path)
        return code, buf.getvalue()

    def test_recorded_output_verdicts_match(self):
        code, out = self.compare_verdicts(self.text)
        self.assertEqual(code, 0, out)
        self.assertIn('verdicts: MATCH', out)
        self.assertIn('all %d lines equal' % len(self.verdicts_of(self.text)), out)

    def test_every_line_is_compared(self):
        # not just the lines with a '|': the drift verdict at the end has none
        self.assertEqual(len(self.verdicts_of(self.text)), len(self.text.splitlines()))
        self.assertTrue(self.text.rstrip('\n').splitlines()[-1].startswith('Largest modified-Jacobi drift'))
        self.assertNotIn('|', self.text.rstrip('\n').splitlines()[-1])

    def test_platform_numeric_drift_still_passes(self):
        # the one real Linux run moved miss(own P) by up to 76 m (0.076 km); the bound is 0.1 km
        drifted = self.text.replace('miss(own P)=0.021', 'miss(own P)=0.097', 1)
        self.assertNotEqual(drifted, self.text)
        code, out = self.compare_verdicts(drifted)
        self.assertEqual(code, 0, out)
        self.assertIn('verdicts: MATCH', out)

    def test_large_miss_change_fails_under_verdicts(self):
        # beyond the 0.1 km miss(own P) bound: a real numeric change must not pass
        got = self.text.replace('miss(own P)=0.021', 'miss(own P)=5.021', 1)
        self.assertNotEqual(got, self.text)
        code, out = self.compare_verdicts(got)
        self.assertEqual(code, 1, out)
        self.assertIn('verdicts: MISMATCH', out)
        self.assertIn('beyond the platform bound', out)
        self.assertIn('0.021 -> 5.021', out)

    def test_large_other_numeric_change_fails_under_verdicts(self):
        # outside miss(own P) the strict tolerance applies: +50% on P must not pass
        got = self.text.replace('P= 27.19', 'P= 40.785', 1)
        self.assertNotEqual(got, self.text)
        code, out = self.compare_verdicts(got)
        self.assertEqual(code, 1, out)
        self.assertIn('verdicts: MISMATCH', out)
        self.assertIn('beyond the platform bound', out)
        self.assertIn('27.19 -> 40.785', out)

    def test_changed_verdict_word_fails(self):
        got = self.text.replace(' km no\n', ' km PASS\n', 1)
        self.assertNotEqual(got, self.text)
        code, out = self.compare_verdicts(got)
        self.assertEqual(code, 1, out)
        self.assertIn('verdicts: MISMATCH', out)
        self.assertIn('km PASS', out)

    def test_changed_drift_verdict_fails(self):
        # the modified-Jacobi drift line carries no '|', and its verdict is a pass/fail
        got = self.text.replace(': OK\n', ': FAIL\n', 1)
        self.assertNotEqual(got, self.text)
        code, out = self.compare_verdicts(got)
        self.assertEqual(code, 1, out)
        self.assertIn('verdicts: MISMATCH', out)
        self.assertIn(': FAIL', out)

    def test_line_count_difference_fails(self):
        code, out = self.compare_verdicts(self.text + 'extra line\n')
        self.assertEqual(code, 1)
        self.assertIn('line count differs', out)

    def test_missing_result_line_fails(self):
        lines = self.text.splitlines()
        row = next(l for l in lines if '|' in l)
        got = '\n'.join(l for l in lines if l != row) + '\n'
        code, out = self.compare_verdicts(got)
        self.assertEqual(code, 1)
        self.assertIn('MISMATCH', out)

    def test_verdicts_without_argument(self):
        proc = subprocess.run([sys.executable, str(RERUN), '--verdicts'],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        self.assertEqual(proc.returncode, 1)
        self.assertIn('--verdicts needs an output file', proc.stderr)

    def test_verdicts_missing_file(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = rerun.compare_verdicts(EXAMPLE / 'no-such-output.txt')
        self.assertEqual(code, 1)
        self.assertIn('does not exist', buf.getvalue())


if __name__ == '__main__':
    unittest.main()
