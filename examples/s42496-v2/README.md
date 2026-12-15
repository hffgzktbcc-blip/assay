# s42496-v2

The rulings-compliant receipt for the same check as the legacy v1 receipt
in [`../s42496/`](../s42496/README.md): Table 2 of De Leo & Pontani (2022),
doi 10.1007/s42496-022-00122-9.

Read [`RECEIPT.md`](RECEIPT.md). Its verdict is "could not check", because
the authors' initial states, integrator and exact constants are not
printed; it lists the real data present and missing, and keeps the v1
hashes visible. The legacy v1 folder was not edited, and v2 reuses its
`check.py`, `rerun.py` and `expected-out.txt` by reference.

From the repository root:

```
python3 examples/s42496/rerun.py --compare examples/s42496/expected-out.txt
python3 examples/s42496/rerun.py --control
```
