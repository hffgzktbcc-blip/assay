# Assay

Assay is a science receipt tool: a paper, thesis or hypothesis goes in, its numbers are checked
against a real rerun, and an honest, rerunnable receipt comes out that a scientist can rerun and use.
It is a sibling product to the ounce-core emulator, with its own identity: it does not import
emulator internals and runs on ordinary tools.

**The honest-receipt principle.** A receipt records what was checked, what was not, what was
assumed, and what could change the answer. It keeps failures and near misses visible, and it never
calls itself "proof" - it is evidence a reader can rerun, not proof of anything.

## Run the first example

`examples/s42496/` is a real receipt for Table 2 of De Leo & Pontani (2022),
doi 10.1007/s42496-022-00122-9, copied from ounce-core.

```
python3 examples/s42496/rerun.py            # runs the check (~13 min on 8 cores), then compares the output hash
python3 examples/s42496/rerun.py --compare examples/s42496/expected-out.txt
python3 examples/s42496/rerun.py --control  # shows the comparison detects a changed output
```

See [SPEC.md](SPEC.md) for the v0 spec and [examples/s42496/RECEIPT.md](examples/s42496/RECEIPT.md)
for the receipt itself.
