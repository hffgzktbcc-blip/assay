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

python3 -m unittest discover -s tests       # tests, standard library only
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

## Further reading

- [SPEC.md](SPEC.md) — the v0 spec.
- [examples/s42496/RECEIPT.md](examples/s42496/RECEIPT.md) — the receipt itself.
- [schema/receipt-v0.md](schema/receipt-v0.md) — the earlier tiered receipt schema.
  SPEC.md wins where they differ.
