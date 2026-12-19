#!/usr/bin/env python3
"""One-command rerun of the retracted-Majorana receipt: run the check, compare the output.

  python3 rerun.py                 # run (seconds), then compare with expected-out.txt
  python3 rerun.py --compare FILE  # compare a saved output only
  python3 rerun.py --control       # the negative control must flip the rule

The strict SHA-256 of the whole output is always reported. Line by line, the non-numeric
text must match exactly and numbers are compared with relative tolerance 1e-9 (absolute
1e-12 at zero), the same rule as examples/s42496. Exit: 0 MATCH or SAME VERDICT, 1 MISMATCH,
2 the pin is wrong (check.py changed since the receipt).

The data is not in this repository: run fetch_data.py first (see CLAIMS.md).
"""
import hashlib
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHECK = HERE / 'check.py'
EXPECTED = HERE / 'expected-out.txt'
CHECK_SHA = '08364df127e4c0a1f1ab3da400a970669144eaa4b4648a11b86d41de7effbf0c'
EXPECTED_SHA = '479d9a21f5438a6f83140f7a9cce10c2bddf016787cf4f05f579c0d446d88765'

REL_TOL = 1e-9
ABS_TOL = 1e-12
NUMBER = re.compile(r'[-+]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def tokens(line):
    parts, pos = [], 0
    for match in NUMBER.finditer(line):
        parts.append(('text', line[pos:match.start()]))
        parts.append(('number', match.group(0)))
        pos = match.end()
    parts.append(('text', line[pos:]))
    return parts


def within(a, b):
    return abs(a - b) <= max(REL_TOL * max(abs(a), abs(b)), ABS_TOL)


def compare(expected_text, got_text):
    """('MATCH'|'TAILS'|'MISMATCH', note): text exact, numbers within tolerance."""
    exp, got = expected_text.splitlines(), got_text.splitlines()
    if len(exp) != len(got):
        return 'MISMATCH', 'line count differs: expected %d, got %d' % (len(exp), len(got))
    tails = 0
    for n, (e, g) in enumerate(zip(exp, got), 1):
        if e == g:
            continue
        et, gt = tokens(e), tokens(g)
        if len(et) != len(gt):
            return 'MISMATCH', 'line %d token structure differs:\n    expected: %s\n    got:      %s' % (n, e, g)
        for (ek, ev), (gk, gv) in zip(et, gt):
            if ek != gk:
                return 'MISMATCH', 'line %d token structure differs:\n    expected: %s\n    got:      %s' % (n, e, g)
            if ek == 'text':
                if ev != gv:
                    return 'MISMATCH', 'line %d text differs:\n    expected: %s\n    got:      %s' % (n, e, g)
            elif not within(float(ev), float(gv)):
                return 'MISMATCH', 'line %d number %s -> %s beyond tolerance' % (n, ev, gv)
            else:
                tails += float(ev) != float(gv)
    return ('TAILS', 'SAME VERDICT, NUMERIC TAILS DIFFER (%d numbers within tolerance)' % tails) \
        if tails else ('MATCH', 'every line and every number is equal')


def report(expected_text, got_text):
    verdict, note = compare(expected_text, got_text)
    print('%s: %s' % (verdict, note))
    return verdict


def main(argv):
    if '--control' in argv:
        rc = subprocess.call([sys.executable, str(CHECK), '--control'])
        print('control exit %d' % rc)
        return rc
    check_sha = sha(CHECK.read_bytes())
    if check_sha != CHECK_SHA:
        print('NOT RUN: check.py sha256 is %s, the receipt pins %s - the receipt is stale'
              % (check_sha, CHECK_SHA))
        return 2
    if '--compare' in argv:
        i = argv.index('--compare')
        if i + 1 >= len(argv):
            return '--compare needs an output file'
        data = Path(argv[i + 1]).read_bytes()
    else:
        out = HERE / 'out.txt'
        with out.open('w') as fh:
            rc = subprocess.call([sys.executable, str(CHECK)], stdout=fh, stderr=subprocess.STDOUT)
        print('check.py exit %d, output saved to %s' % (rc, out))
        data = out.read_bytes()
    got_sha = sha(data)
    print('strict: %s: output sha256 %s'
          % ('MATCH' if got_sha == EXPECTED_SHA else 'MISMATCH', got_sha))
    if not EXPECTED.is_file():
        return 0 if got_sha == EXPECTED_SHA else 1
    return 0 if report(EXPECTED.read_text(), data.decode(errors='replace')) != 'MISMATCH' else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
