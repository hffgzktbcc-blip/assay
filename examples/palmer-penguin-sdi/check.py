#!/usr/bin/env python3
"""Second-domain check: Table 2 size dimorphism indices of Gorman et al. (2014).

Paper: K. B. Gorman, T. D. Williams, W. R. Fraser, PLoS ONE 9(3): e90081 (2014),
doi:10.1371/journal.pone.0090081.
Data: penguins_raw.csv from the palmerpenguins package (CC0 1.0), commit
8957207b78d6ccd1b4654a9dd9c9041b657478ab, fetched by fetch_data.py.

The claim is the paper's Table 2 SDI column: for each species and trait,
SDI = larger-sex mean / smaller-sex mean - 1, signed negative when males are larger
(the paper's Methods, following Lovich & Gibbons). The primary analysis set applies the
paper's own exclusion (clutch completion observed) to sex-known individuals.
See CLAIMS.md for the printed values and the pre-registered rule.

Standard library only. The pinned input is verified by SHA-256 first.

Usage: python3 check.py [--control]
"""
import csv
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / 'data'

PINNED = {
    'penguins_raw.csv': '144f623143c9360fd77322a4f86acb06dc198814dbd2669724c63e6457b907bd',
}

# (species prefix in the data, printed table label), in output order.
SPECIES = [('Adelie', 'Adelie'), ('Chinstrap', 'Chinstrap'), ('Gentoo', 'Gentoo')]
# (data column, printed label, {species prefix: printed SDI from Table 2})
TRAITS = [
    ('Culmen Length (mm)', 'Culmen length',
     {'Adelie': -0.09, 'Chinstrap': -0.11, 'Gentoo': -0.08}),
    ('Culmen Depth (mm)', 'Culmen depth',
     {'Adelie': -0.08, 'Chinstrap': -0.10, 'Gentoo': -0.10}),
    ('Flipper Length (mm)', 'Flipper length',
     {'Adelie': -0.02, 'Chinstrap': -0.05, 'Gentoo': -0.04}),
    ('Body Mass (g)', 'Body mass',
     {'Adelie': -0.20, 'Chinstrap': -0.10, 'Gentoo': -0.17}),
]

TOL = 0.01        # one unit in the last printed place (Table 2 is printed to 2 dp)
ROUND_TOL = 0.005  # strict 2 dp rounding interval, reported for transparency


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_file(path, pinned):
    """Return None if path has the pinned SHA-256, else the reason it is refused."""
    path = Path(path)
    if not path.is_file():
        return 'missing'
    got = sha256_file(path)
    if got != pinned:
        return 'sha256 %s != pinned %s' % (got, pinned)
    return None


def verify_inputs():
    lines, ok = [], True
    for name, pinned in PINNED.items():
        problem = verify_file(DATA / name, pinned)
        if problem == 'missing':
            lines.append('  %-20s MISSING - run fetch_data.py first' % name)
            ok = False
        elif problem:
            lines.append('  %-20s REFUSED: %s' % (name, problem))
            ok = False
        else:
            lines.append('  %-20s sha256 ok' % name)
    return ok, lines


def read_rows():
    with open(DATA / 'penguins_raw.csv', newline='') as fh:
        return list(csv.DictReader(fh))


def species_of(row):
    return row['Species'].split()[0]


def in_set(row, clutch_filter):
    if row['Sex'] not in ('MALE', 'FEMALE'):
        return False
    return not clutch_filter or row['Clutch Completion'] == 'Yes'


def mean(values):
    return sum(values) / len(values)


def compute_sdis(rows, clutch_filter=True, swap_sexes=False):
    """Return {(species, column): {'sdi', 'printed', 'n_male', 'n_female'}}."""
    male, female = ('FEMALE', 'MALE') if swap_sexes else ('MALE', 'FEMALE')
    out = {}
    for prefix, _label in SPECIES:
        subset = [r for r in rows if species_of(r) == prefix and in_set(r, clutch_filter)]
        for column, _tlabel, printed in TRAITS:
            mvals = [float(r[column]) for r in subset
                     if r['Sex'] == male and r[column] != 'NA']
            fvals = [float(r[column]) for r in subset
                     if r['Sex'] == female and r[column] != 'NA']
            mmean, fmean = mean(mvals), mean(fvals)
            if mmean >= fmean:
                sdi = 1.0 - mmean / fmean
            else:
                sdi = fmean / mmean - 1.0
            out[(prefix, column)] = {'sdi': sdi, 'printed': printed[prefix],
                                     'n_male': len(mvals), 'n_female': len(fvals)}
    return out


def count_within(results, tol=TOL):
    return sum(1 for r in results.values() if abs(r['sdi'] - r['printed']) <= tol)


def passes(results, tol=TOL):
    """The pre-registered rule: every cell within tol of the printed value."""
    return count_within(results, tol) == len(results)


def set_counts(rows, clutch_filter=True):
    counts = {}
    for prefix, _label in SPECIES:
        counts[prefix] = sum(1 for r in rows
                             if species_of(r) == prefix and in_set(r, clutch_filter))
    return counts


def cell_line(prefix, tlabel, result):
    diff = result['sdi'] - result['printed']
    verdict = 'PASS' if abs(diff) <= TOL else 'FAIL'
    return '  %-10s %-14s computed %+0.4f  printed %+0.2f  diff %+0.4f  %s' % (
        prefix, tlabel, result['sdi'], result['printed'], diff, verdict)


def main(argv):
    control = '--control' in argv
    print('Palmer penguin size dimorphism check (second domain: biology)')
    print('Paper: Gorman et al., PLoS ONE 9(3): e90081 (2014), doi:10.1371/journal.pone.0090081')
    print('Data:  palmerpenguins penguins_raw.csv (CC0 1.0), pinned commit, fetched by fetch_data.py')
    print('Inputs (SHA-256 verified):')
    ok, lines = verify_inputs()
    for text in lines:
        print(text)
    if not ok:
        return 1

    rows = read_rows()
    primary = compute_sdis(rows, clutch_filter=True)
    swapped = compute_sdis(rows, clutch_filter=True, swap_sexes=True)
    sensitivity = compute_sdis(rows, clutch_filter=False)

    counts = set_counts(rows, clutch_filter=True)
    print('Rule (CLAIMS.md, fixed before this recorded run):')
    print('  SDI = larger-sex mean / smaller-sex mean - 1, negative when males are larger;')
    print('  reproduce iff all 12 Table 2 SDIs are within 0.01 of the printed values.')
    print('Analysis set (sex known, clutch completion Yes): n=%d (Adelie %d, Chinstrap %d, Gentoo %d)'
          % (sum(counts.values()), counts['Adelie'], counts['Chinstrap'], counts['Gentoo']))
    print('Table 2 SDIs, primary reading:')
    for prefix, _label in SPECIES:
        for column, tlabel, _printed in TRAITS:
            print(cell_line(prefix, tlabel, primary[(prefix, column)]))

    primary_ok = passes(primary)
    swapped_ok = passes(swapped)
    print('Positive control (primary reading): %d/12 within 0.01, %d/12 within 0.005 (strict rounding) - %s'
          % (count_within(primary), count_within(primary, ROUND_TOL),
             'PASS' if primary_ok else 'FAIL'))
    print('Negative control (MALE/FEMALE labels swapped): %d/12 within 0.01 - %s'
          % (count_within(swapped), 'PASS' if swapped_ok else 'FAIL'))

    scounts = set_counts(rows, clutch_filter=False)
    print('Sensitivity (no clutch-completion filter): n=%d (Adelie %d, Chinstrap %d, Gentoo %d); %d/12 within 0.01 - %s'
          % (sum(scounts.values()), scounts['Adelie'], scounts['Chinstrap'], scounts['Gentoo'],
             count_within(sensitivity), 'PASS' if passes(sensitivity) else 'FAIL'))

    if control:
        flipped = primary_ok and not swapped_ok
        print('CONTROL: %s (the rule passes the primary reading and fails the label swap)'
              % ('FLIP OK' if flipped else 'FLIP FAILED'))
        return 0 if flipped else 1

    if swapped_ok:
        print('VERDICT: could_not_check - the rule cannot flip (label swap still passes)')
        return 1
    if primary_ok:
        print('VERDICT: the printed Table 2 SDIs are reproduced under the paper\'s exclusion')
        print('         (all 12 within one printed digit, 0.01).')
    else:
        worst = max(primary.values(), key=lambda r: abs(r['sdi'] - r['printed']))
        print('VERDICT: the printed Table 2 SDIs are NOT reproduced under the paper\'s exclusion')
        print('         (worst cell off by %.4f, rule allows 0.01).'
              % abs(worst['sdi'] - worst['printed']))
    print('Scope: Table 2 SDIs only; not the paper\'s models, and not about the authors.')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
