# Receipt: How long can you trust a Starlink TLE?

Paper: D. Jankovic, "How long can you trust a Starlink TLE? An empirical comparison of SGP4 and high-fidelity propagation against operator-updated truth across a megaconstellation" (2026), arXiv [2605.19850](https://arxiv.org/abs/2605.19850) (CC BY 4.0). Scope and claim tolerances: [CLAIMS.md](CLAIMS.md).

**Verdict: could not check** in full. Eight of nine release-table claim groups (`C1`-`C6`, `C7a`, `C8a`) match the released Zenodo parquet bundle (`check-output.txt`); `C7b` (50 m / 200 m maneuver-sweep outputs) is absent from the bundle, `C8b` (paper prose pooled CdA values: baseline `19.5 km`, pooled `-8.9%`/`+11.0%`, per-cell peak `+-17.1%`) is not recovered from the release (`10.23 km`, `-1.8%`/`+1.8%`), and the original v1 pre-data negative control (`control 1`) did not flip and stays `FAIL` on record (`NC-2`/`PC-1` were added in v3 post-data as algebraic OLS sanity controls).

## Summary (`check-output.txt`)

| Claim / Control | What was checked | Recorded result |
|---|---|---|
| `C1`-`C6` | Table 2 counts, Table 5 `k`, `A`, `R^2`, LRT categories, Table 6 hi-fid win fractions | `PASS` |
| `C7a` | Table 11 maneuver baseline medians (`100 m` corpus) | `PASS` |
| `C7b` | 50 m / 200 m sweep shifts (sweep outputs missing from Zenodo bundle) | `could_not_check` |
| `C8a` | Table 10 CdA sensitivity medians and release summary pooled figures | `PASS` |
| `C8b` | Paper Sec. IV / App. C prose pooled CdA figures (`19.5 km`, `-8.9%`/`+11.0%`) | `not reproduced` (recorded L4 discrepancy) |
| `NC` (`control 1`, v1 pre-data) | One satellite (`53212`) `dr_hifi_km x 10` in `550/v1.x` | `FAIL` (`k` `0.995 -> 1.008`, did not flip) |
| `NC-posthoc` (`controls 2+3`) | Wrong column / `+1` slope injection (added after control 1 failed) | `PASS` |
| `PC-1` / `NC-2` (`v3` post-data algebraic) | Every error `x 10` (`PC-1`) and `x (dt/1h)` (`NC-2`: `k` `+1` identity) | `PASS` (`k` `0.994602` / `1.994602`) |

## Rerun it

```bash
python3 checks/paper-2605.19850/fetch_data.py
python3 checks/paper-2605.19850/check.py
```

- `checks/paper-2605.19850/check.py` SHA-256: `d2c592209e2e43d8e0b6a54e723c10176c9badb9e142379997e1138d6d200cd8`
- `checks/paper-2605.19850/check-output.txt` SHA-256: `949b8bdfe70312fd3361d08ff8f926e0d72c4970a869941fcd89218bebfcd52a`
- Revision note (2026-12-22): wording-only update on `PC-1`/`NC-2` (`v3 post-data algebraic`) with unchanged calculations/numbers; prior `b66fa80` pins were `check.py` `030fc17812ad2734525f838ebead4a26783ca6bbebacf613f66861544bf85f92` and `check-output.txt` `c3d92513d78eabeb4bf1b238a258918b354fd7fc16c13b75182d5ae598afdf5c`.

## Limits

- The GMAT sweep (~10 h on 8 cores in the paper) is not rerun (`T1`/`T4`/`T5` unattempted); this receipt checks the paper's statistical tables against its released sweep outputs only.
- No `ounce-core` emulator run or chip comparison is claimed here.
