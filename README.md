# Assay

Assay is a science receipt tool: a paper, thesis or hypothesis goes in, its numbers are checked
against real data, and an honest, rerunnable receipt comes out that a scientist can rerun and use.
It is a sibling product to the ounce-core emulator, with its own identity: it does not import
emulator internals and runs on ordinary tools.

**The honest-receipt principle.** A receipt records what was checked, what was not, what was
assumed, and what could change the answer. It keeps failures and near misses visible, and it never
calls itself "proof" - it is evidence a reader can rerun, not proof of anything.

## Run the first example

`examples/s42496/` is a real receipt for Table 2 of De Leo & Pontani (2022),
doi 10.1007/s42496-022-00122-9, copied from ounce-core. It is a **legacy** example: it predates the
owner's three rulings (real data required, receipts are versioned, "could not check" as the default
verdict), so it shows the mechanics, not the template for a new receipt.

```
python3 examples/s42496/rerun.py            # runs the check (~13 min on 8 cores), then compares
python3 examples/s42496/rerun.py --compare examples/s42496/expected-out.txt
python3 examples/s42496/rerun.py --verdicts examples/s42496/expected-out.txt  # gate: words exact, numbers bounded (miss(own P) may move 0.1 km)
python3 examples/s42496/rerun.py --control  # a known-good row and a float tail must pass; a 50% numeric change and changed text must fail

python3 -m unittest discover -s tests       # tests, standard library only
```

The comparison keeps the strict SHA-256 of the whole output as one result, and also compares line by
line: non-numeric text must match exactly, numbers with a fixed relative tolerance of `1e-9`
(absolute `1e-12` at zero). A text difference, or any number beyond the tolerance, is a MISMATCH
(exit 1); numbers within the tolerance with identical text are SAME VERDICT, NUMERIC TAILS DIFFER
(exit 0, with the count); otherwise MATCH. SPEC.md has the full rule.

CI runs `check.py` for real (about 13 minutes) and then gates on `--verdicts` (the default rerun
gates on it too), which compares every line's words exactly and bounds the numbers: the strict
tolerance everywhere, except `miss(own P)` within 0.1 km. That is on purpose: that one field moved
by up to 76 m between the recorded macOS arm64 output and a real Linux x86_64 run, so the strict
numeric comparison alone reports MISMATCH anywhere else (audit 2026-12-14, assay M1). A changed
verdict word, a changed line, a changed line count, or a larger numeric change still fails.
`--compare` remains the strict author-platform pin. Before this the CI step compared
`expected-out.txt` with itself and could never fail (audit 2026-12-14, assay M2).

See [SPEC.md](SPEC.md) for the v0 spec and [examples/s42496/RECEIPT.md](examples/s42496/RECEIPT.md)
for the receipt itself.

[schema/receipt-v0.md](schema/receipt-v0.md) is the earlier tiered receipt schema; SPEC.md wins where they
differ.
