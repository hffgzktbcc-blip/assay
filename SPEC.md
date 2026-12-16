# Assay spec v0

Status: first draft, grounded only in the s42496 example receipt. Anything the example does not
demonstrate is left as an open question at the end, not decided here.

## The s42496 example is legacy

The s42496 receipt predates the owner rulings below: it was built from the paper alone, has a single
version, and reports a verdict instead of defaulting to "could not check". It is kept as a legacy
example of the mechanics, not as the template for new receipts.

## What a receipt is

A receipt records one check of one named claim from a paper, thesis or hypothesis against an
executed rerun, and states what it does and does not establish. It is not proof. It is evidence a
reader can rerun.

## Inputs

The s42496 receipt is made of:

- **The paper**, identified by title, authors, year and DOI, plus the SHA-256 of the PDF actually
  read (`CLAIMS.md`).
- **A named claim**: one table, figure or statement - here Table 2, four rows.
- **The printed numbers**, transcribed with page anchors, and the paper's equations and statements
  they rest on (`CLAIMS.md`).
- **The assumptions the paper does not print**: constants, units, time unit, integrator - listed
  explicitly so a reader can see what was supplied by the checker.
- **A pass rule**, written before the first run (`CLAIMS.md`).
- **A check program** (`check.py`), standard library only, deterministic for a given platform.
- **A recorded output** (`expected-out.txt`) and its SHA-256.

## Flow: run, compare, control

`rerun.py` does three things:

1. **Refuse to run on a stale receipt**: if `check.py`'s SHA-256 differs from the pinned value, it
   exits 2 without running.
2. **Run** `check.py` and save its output.
3. **Compare** the output two ways:
   - **Strict hash**: the SHA-256 of the whole output against the recorded one, reported as MATCH or
     MISMATCH. It is environment-dependent, so it is one result, not the only one.
   - **Structured comparison**, line by line: the non-numeric text must match exactly; numbers
     inside a line are compared with a fixed relative tolerance of `1e-9` (absolute `1e-12` at
     zero), chosen before the run and not tuned to a result. Any of these is **MISMATCH**, exit 1:
     text differs anywhere, the line count differs, or any number differs beyond the tolerance
     (the first few offending lines are listed with full context and the largest relative
     difference). Text matches and every number is within the tolerance: **SAME VERDICT, NUMERIC
     TAILS DIFFER** (with the count), exit 0. No difference at all: **MATCH**.

`--compare FILE` checks an output saved earlier. `--control` runs the comparison on a known-good row
(it must MATCH), on the same row with a float tail inside the tolerance (it must report SAME VERDICT,
not fail), on the same row with one number 50% larger (it must report MISMATCH), and on a row with
changed text (it must report MISMATCH). A comparison that can neither pass nor fail is not evidence.

`--verdicts FILE` (also the gate for the default rerun) compares the words of every line and the
line count exactly, and bounds the numbers: the strict `1e-9` tolerance everywhere, except
`miss(own P)`, which may move by 0.1 km. That one field is printed in km to 3 decimals and moved by
up to 0.076 km between the recorded macOS arm64 output and a real Linux x86_64 run (audit
2026-12-14, assay M1), so the strict numeric comparison alone is pinned to the author's platform
and is a MISMATCH anywhere else. CI runs `--control` first (the comparison must pass a known-good
row and fail a changed one), then runs `check.py` for real and gates on `--verdicts`: a changed
verdict word (including the modified-Jacobi drift line, which has no `|`), a changed line, a changed
line count, or a number beyond the bound is a MISMATCH, exit 1. `--compare` remains the strict pin,
and the strict SHA-256 is reported either way.

## Receipt fields

- Title and DOI of the paper.
- **Verdict**, scoped: here "does not reproduce under any reading we tried", followed by what it does
  *not* say (not that the authors' orbits do not exist; nothing about real spacecraft).
- **Rerun it**: the command, the `check.py` hash, the output hash, the environment (Python version,
  platform, runtime), and whether any other instrument was used (here: ounce-core was not used and no
  chip comparison is claimed).
- **Per-row results**: the paper's values against the rerun's values, and why each row fails.
- **Reading this fairly**: near misses, weak evidence, and what the paper does not print.
- **Limits**: sampling, parameter ranges, one integrator and its drift limit, what was not
  independently reviewed, which tables were not checked.
- **Full output.**

## Hashes

- `check.py`: `92b2cf8d1943584c110d63b173d64f9cfa565b2f2dccf847ff7bee7fe2d9d459`
- expected output: `8ee5f2322f82e85fecfafdfc4573ff79180a28e18341bda3be5b5fd8bca7c22e`

The hash is over the exact bytes. It is environment-dependent: a different Python or maths library
may change the last digits, and therefore the hash. The receipt records the environment it was
recorded in. The strict hash is one result; the structured comparison above decides whether a
difference is a changed verdict or only numeric tails.

## Honest receipt vs pass/fail claim

A pass/fail claim says "the paper is right" or "the paper is wrong". An honest receipt instead:

- names what was checked and what was not;
- fixes the pass rule before the run, and discloses every reading or range added after it;
- reports the verdict about the printed table and the rerun, not about nature;
- keeps near misses and weak evidence visible;
- records assumptions and environment so a reader can see what could change the answer;
- includes a control showing the comparison can fail;
- never calls itself proof.

A failure is a statement about the readings tried, not about the authors.

## Owner rulings (2026-12-13)

1. **Inputs: data-driven, real data required.** A paper alone is not enough. The receipt must record
   which real data, code or initial states were available and where they came from; if the authors'
   material is missing, the receipt says so instead of silently guessing.
2. **Receipts can be built upon and improved.** A receipt is versioned: a later version may widen
   readings, fix a bug, or add data, but it never silently edits its predecessor. Each version
   discloses what changed and why, and keeps the earlier hash visible.
3. **Verdict when the paper does not print enough:** default to **"could not check"**, listing
   exactly what is missing. The owner is still learning the vocabulary, so this is a provisional
   default, not a final ruling - never turn it into a green.

## Still open (technical, decide by evidence)

- **Reproducibility**: the output hash depends on Python, maths library and platform - one canonical
  environment for MATCH, or per-platform pins? The s42496 receipt records its environment. The
  structured comparison now separates a changed verdict from numeric tails, but whether the strict
  hash should be pinned per platform is still to be settled by evidence from a real second platform.
