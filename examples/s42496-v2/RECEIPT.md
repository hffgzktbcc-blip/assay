# Receipt v2: Table 2 of De Leo & Pontani (2022), doi 10.1007/s42496-022-00122-9

Version 2, beside the legacy v1 receipt in `examples/s42496/`. This version
applies the three owner rulings in `SPEC.md` ("Owner rulings (2026-12-13)"):
list the real data present and missing, keep the earlier version and its
hashes visible, and default the verdict to "could not check" where the
authors' inputs are not printed. v1 was not edited.

**Verdict: could not check.** The paper as read does not print the authors'
initial states at full precision, their integrator, or the exact constants
they used (listed under "Missing" below), so whether the authors' own
orbits reproduce cannot be checked from the printed paper alone. This is
not a pass. The v1 wording "does not reproduce under any reading we tried"
is superseded as the overall verdict here; v1's recorded result about the
printed table under the readings it tried (0 of 4 rows passing) is kept by
reference in `examples/s42496/RECEIPT.md`, not repeated as this verdict.
v1 itself says that result does not show the authors' orbits do not exist
and says nothing about real spacecraft.

## Rerun it

From the repository root, using the v1 material by reference (v2 adds no
code and no new numbers):

```
python3 examples/s42496/rerun.py --compare examples/s42496/expected-out.txt
python3 examples/s42496/rerun.py --control
python3 examples/s42496/rerun.py            # full rerun, about 13 minutes on 8 cores
```

`rerun.py` refuses to run if `examples/s42496/check.py` no longer matches
its pin, then compares the output with `examples/s42496/expected-out.txt`.
See `examples/s42496/RECEIPT.md` ("Rerun it") for the comparison rule and
exit codes.

## Hashes (v1, kept visible)

- check.py SHA-256: `92b2cf8d1943584c110d63b173d64f9cfa565b2f2dccf847ff7bee7fe2d9d459`
- expected-out.txt SHA-256: `8ee5f2322f82e85fecfafdfc4573ff79180a28e18341bda3be5b5fd8bca7c22e`
- Paper PDF as read, from `examples/s42496/CLAIMS.md`:
  `6258bae55543acd607d6764fe66c790fa241c4a0d443982e64b469d3af25fe81`
- Recorded in v1: Python 3.9.6 on macOS arm64, standard library only,
  about 13 minutes on 8 cores. The output hash is environment-dependent;
  another platform may change the last digits (see `SPEC.md`, "Hashes").

## Real data: present and missing

### Present

- The paper, identified in `examples/s42496/CLAIMS.md` (title, authors,
  DOI, PDF hash above), and the printed Table 2 numbers it transcribes:
  for orbits (a)-(d), C0, thrust angle, x0, the sign of y0', D_moon and T.
- The printed equations and statements those numbers rest on, also listed
  in `examples/s42496/CLAIMS.md`, plus the pass rule fixed before the
  first run.
- The checker's real rerun material in this repo:
  `examples/s42496/check.py`, `examples/s42496/rerun.py`,
  `examples/s42496/expected-out.txt`, `examples/s42496/CLAIMS.md` and
  `examples/s42496/RECEIPT.md` (v1, with its per-row results, limits and
  full output, referenced here rather than copied).
- Checker-supplied assumptions, labelled as such in v1 (not authors'
  data): DU = 384400 km and Moon radius = 1737.4 km, and the TU values
  tried. These are in `examples/s42496/CLAIMS.md` ("What the paper does
  not print (our assumptions)") and at the top of `check.py`.

### Missing

Not printed in the paper as read, and not present in this repository
(`examples/s42496/CLAIMS.md`, "What the paper does not print";
`examples/s42496/RECEIPT.md`, "Reading this fairly"):

- the authors' initial states at full precision, and any authors' code
  or initial-state file;
- the authors' integrator and its tolerance;
- DU in km and TU in seconds as used by the authors;
- the Moon radius as used by the authors;
- more digits of C0 and x0 beyond those printed.

Until those are available, the verdict stays "could not check" rather
than guessed.

## What changed from v1

- v1 was not edited: `examples/s42496/` is unchanged by this addition.
- Added here: the present/missing inventory above (ruling 1), this
  versioning note with the v1 hashes kept visible (ruling 2), and the
  "could not check" default verdict (ruling 3).
- Not changed: no rerun was done for v2, and no new readings, numbers or
  code were added. Per-row results, near misses, limits and the full
  recorded output remain in v1 (`examples/s42496/RECEIPT.md` and
  `examples/s42496/expected-out.txt`).

## Limits

- Tables 1 and 3 of the paper are not checked (v1, "Limits of this check").
- Not independently reviewed (v1).
- "Could not check" is a statement about the printed inputs available
  here, not about the authors' orbits themselves and not about real
  spacecraft.
