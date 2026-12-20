# Assay

Assay is a science receipt tool. A paper, thesis, or hypothesis goes in. Its numbers are
checked against real data. An honest, rerunnable receipt comes out — one a scientist can
rerun and use.

It is a sibling product to the ounce-core emulator, with its own identity. It does not
import emulator internals, and it runs on ordinary tools.

**The honest-receipt principle.** A receipt records what was checked, what was not, what
was assumed, and what could change the answer. It keeps failures and near misses visible.
It never calls itself "proof". It is evidence a reader can rerun, not proof of anything.

## Run the first example

`examples/s42496/` is a real receipt for Table 2 of De Leo & Pontani (2022),
doi 10.1007/s42496-022-00122-9, copied from ounce-core.

It is a **legacy** example. It predates the owner's three rulings — real data required,
receipts are versioned, and "could not check" as the default verdict. So it shows the
mechanics, not the template for a new receipt.

```bash
python3 examples/s42496/rerun.py            # run the check (~13 min on 8 cores), then compare
python3 examples/s42496/rerun.py --compare examples/s42496/expected-out.txt
python3 examples/s42496/rerun.py --verdicts examples/s42496/expected-out.txt  # gate: words exact, numbers bounded (see below)
python3 examples/s42496/rerun.py --control  # known-good row and float tail must pass; 50% change and changed text must fail

python3 -m unittest discover -s tests       # tests; numpy-dependent tests skip if numpy is missing (CI installs numpy 2.0.2)
```

### How the comparison works

The comparison keeps the strict SHA-256 of the whole output as one result. It also
compares line by line:

- Non-numeric text must match exactly.
- Numbers use a fixed relative tolerance of `1e-9` (absolute `1e-12` at zero).

The results are:

- A text difference, or any number beyond the tolerance: **MISMATCH** (exit 1).
- Numbers within the tolerance, with identical text: **SAME VERDICT, NUMERIC TAILS DIFFER**
  (exit 0, with the count).
- Otherwise: **MATCH**.

[SPEC.md](SPEC.md) has the full rule.

### What CI runs

CI runs `examples/s42496/rerun.py --control` first. It must pass: the comparison has to
MATCH a known-good row, report a float tail inside the tolerance as SAME VERDICT (not a
failure), and report MISMATCH for a 50% numeric change and for changed text. A comparison
that can neither pass nor fail is not evidence.

CI then runs `examples/s42496/check.py` for real (about 13 minutes) and gates on
`--verdicts`. The default rerun gates on `--verdicts` too.

`--verdicts` compares every line's words exactly and bounds the numbers. It uses the
strict tolerance everywhere, except `miss(own P)`, which may move within 0.1 km.

That exception is on purpose. That one field moved by up to 76 m between the recorded
macOS arm64 output and a real Linux x86_64 run. So the strict numeric comparison alone
reports MISMATCH anywhere else (audit 2026-12-14, assay M1).

A changed verdict word, a changed line, a changed line count, or a larger numeric change
still fails. `--compare` remains the strict author-platform pin.

Before this, the CI step compared `expected-out.txt` with itself. It could never fail
(audit 2026-12-14, assay M2).

## List the checks

`python3 -m assay.cli list` prints one line per check under `checks/` and
`examples/`: its name, domain, what it checks, the verdict its receipt records, and the
receipt path.

Some of the lines it prints:

```
paper-2605.19850 | paper | How long can you trust a Starlink TLE? | not reproduced | checks/paper-2605.19850/check-output.txt
paper-firas-1996 | paper | the CMB monopole spectrum is a blackbody at 2.725 K (COBE/FIRAS) | match | checks/paper-firas-1996/expected-out.txt
s42496-v2 | example | Table 2 of De Leo & Pontani (2022), doi 10.1007/s42496-022-00122-9 | could not check | examples/s42496-v2/RECEIPT.md
scipy-opt | runner | scipy nonlinear least squares on the guest rootfs: Docker arm64 native vs ounce-core Tier-4. | no receipt
```

It reads recorded files only and runs nothing. `domain` is the kind of check: `runner`
(it has a `check.json`), `paper`, or `example`. The verdict is `match`, `not reproduced` or
`could not check`, read only from an explicit verdict statement in the receipt. A check with
no receipt says `no receipt`; a receipt that states no overall verdict says `no verdict`.
The index never invents one.

## Further reading

- [SPEC.md](SPEC.md) — the v0 spec.
- [examples/s42496/RECEIPT.md](examples/s42496/RECEIPT.md) — the receipt itself.
- [schema/receipt-v0.md](schema/receipt-v0.md) — the earlier tiered receipt schema.
  SPEC.md wins where they differ.
