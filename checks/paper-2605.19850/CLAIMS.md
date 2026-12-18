# Claims under check: How long can you trust a Starlink TLE?

> **Negative-control status.** `control 1` (the sole pre-data pre-registered negative control
> from v1) did NOT flip and remains FAIL on record: multiplying one satellite's `dr_hifi_km`
> values by 10 in cell 550/v1.x moved k only from 0.995 to 1.008, inside the paper's printed CI
> [0.95, 1.04]. Controls NC-2/PC-1 were added in revision v3 (2026-12-15) *after* v1/v2 base
> outputs had been observed (before the v3 validating control rerun), using OLS shift identities
> (`y + c`, `y + x`) rather than parameters fitted to the data. Observed: NC-2 moved k
> 0.994602 -> 1.994602 (bootstrap CI [0.950366, 1.037198] -> [1.950366, 2.037198]), flipping
> the two-sided C2 verdict PASS -> FAIL; PC-1 (every error x10) left k and its CI unchanged,
> verdict PASS. Controls 2 and 3 remain post hoc. Because NC-2/PC-1 were added post-data, this
> check has no pre-data pre-registered negative control that flipped; see [RECEIPT.md](RECEIPT.md).

Paper: D. Jankovic, "How long can you trust a Starlink TLE? An empirical comparison of
SGP4 and high-fidelity propagation against operator-updated truth across a
megaconstellation", 2026, arXiv [2605.19850](https://arxiv.org/abs/2605.19850) (CC BY 4.0).

Data and code:
- Zenodo [10.5281/zenodo.20370326](https://doi.org/10.5281/zenodo.20370326) (concept
  10.5281/zenodo.20277028), MIT license: `bundle.zip` 13,287,717 bytes, md5
  `76bd0e23901eecaade928fd6feac4705` (verified after download).
- GitHub `astro-tools/paper-tle-divergence-atlas`, MIT, cloned at commit
  `9f19e84e0183d34985cdd61e137d878d9444f780`.

Paper tables extracted from the manuscript LaTeX fragments into `paper-tables/` (see
`extract_tables.py`); `check.py` prints their sha256 in `check-output.txt`.

`hypothesis`: the numbers published in Tables 2, 5, 6, 10 and 11 come out of the
released sweep-output parquet files (`all_runs.parquet` and the sensitivity subsets) under the
estimators the paper describes.

`null`: the published numbers cannot be recovered from the released data with the described
estimators within the pre-registered tolerances.

`revision`: v2 (2026-12-13, after review 1) added C8b and the pooled-baseline 1e-9 comparison,
relabelled C7b's source, split C8, and corrected C1 wording. No pass criterion was loosened; the
baseline check passes under the same pooling definition used in v1. C8b was added after review 1
and is not pre-registered in the v1 sense - it is recorded as a discrepancy. v3 (2026-12-15) adds
post-data OLS algebraic controls NC-2/PC-1 below before the validating control rerun; no pass
criterion changed, and v1 pre-data control 1 stays FAIL on record.

## Claims

| id | statement | where | tolerance (pre-registered) | paper value | what we compute |
| --- | --- | --- | --- | --- | --- |
| C1 | corpus: 24,641 pairs over 501 satellites, per (shell, generation) as in Table 2 | Table 2, Sec. III | every count exact | 540: 52/7427/0; 550: 37/2586/6908; 560: 65/4629/2937; total 24,641 | group `all_runs.parquet` by (alt_shell, generation) and count pairs (rows); the Table 2 counts are pairs, not unique satellites. Unique satellites overall: 501. Wording corrected after review; the tolerance is unchanged. |
| C2 | power-law exponent k per (shell, pooled gen, propagator) | Table 5 | our k inside the printed 95% CI widened by half the last printed digit of the point value; AND our own satellite-level bootstrap 95% CI (1,000 resamples, seed 42) contains the paper's k | 10 values | OLS of log10(error) on log10(actual_dt_sec/3600) per cell |
| C3 | power-law coefficient A per cell | Table 5 | same two-sided CI rule as C2 | 10 values | A = 10^intercept |
| C4 | coefficient of determination R² per cell | Table 5 | abs difference <= 0.01 (printed to 2 dp) | 10 values | 1 - RSS/TSS |
| C5 | likelihood-ratio-test categories for k=1 and k=2 nulls | Table 5 | every printed "<1e-3" must be < 1e-3 and every printed number must match within 0.05 (one value: 0.760) | 20 values | LR = n ln(RSS_c/RSS), chi2(1) survival |
| C6 | hi-fid wins fraction (3D L2 and along-track) per (shell, dt) and pooled | Table 6 | n_pairs exact; percentage within 0.1 pp for all 16 rows | 16 rows | fraction of pairs with dr_hifi_km < dr_sgp4_km (and abs along-track) |
| C7a | maneuver-threshold baseline: per-cell hi-fid medians (100 m corpus) and the pooled median | Table 11 | median within 0.005 km; pooled median within 0.001 km | 12 rows + pooled | median dr_hifi_km per (shell, dt) from `all_runs.parquet` |
| C7b | the 50 m / 200 m relative shifts | Table 11 (paper, per-cell) | could_not_check: the 50 m / 200 m sweep outputs are not in the released bundle (only the TLE caches). The quoted -19.48% / +12.99% are the RELEASE summary (`maneuver_threshold_summary.json`), not paper values. | release summary only | not recomputable from the bundle |
| C8a | CdA sensitivity: per-cell hi-fid medians and 0.8x/1.2x relative shifts, plus the release summary's pooled baseline/shifts/max | Table 10; `cda_sensitivity_summary.json` | median within 0.005 km; shift within 0.1 pp (per cell); pooled baseline within 1e-9; pooled shift within 0.05 pp; max abs shift within 0.1 pp | 8 rows + 4 pooled | median dr_hifi_km on the cda_low / baseline / cda_high parquets (baseline restricted to the same run_ids; pooled = median of per-cell medians per `sweep/cda_sensitivity_table.py::compute_summary`) |
| C8b | the paper's PROSE pooled CdA numbers (baseline 19.5 km, pooled -8.9%/+11.0%, per-cell peak +-17.1%) | paper Sec. IV / App. C prose | not reproducible from the release by any reading tried (pair-level medians: 10.23 km, -1.8%/+1.8%) | 19.5 km, -8.9%, +11.0%, +-17.1% | recorded as a discrepancy (L4), not counted in C8a |

Negative control (mandatory): control 1, pre-registered: one satellite's `dr_hifi_km` values in
cell 550/v1.x multiplied by 10; the C2 k for that cell must leave the paper's printed CI. It did
NOT flip (k 0.995 -> 1.008) and is recorded as FAIL. Controls 2 (wrong column) and 3 (injected
slope +1) were added after that result, are labelled post hoc, and are not a pass basis for the
pre-registered control.

Post-data algebraic controls NC-2/PC-1 (revision v3, added after v1/v2 base results were inspected
and before the validating control rerun; v1 control 1 above stays FAIL on record). Cell: 550/v1.x hi-fid. Paper values from
`paper-tables/table5_powerlaw.csv`: k 0.99, printed CI [0.95, 1.04]; the C2 rule widens that CI
by half the last printed digit of the point value (0.005), giving [0.945, 1.045], width 0.10.
The verdict under test is the full two-sided C2 verdict for this cell: our k inside the widened
paper CI AND the paper k inside our satellite-bootstrap 95% CI.

Why the flip is forced by maths, not luck. For OLS with an intercept, for any data:
`slope(y + c) = slope(y)` for any constant c, and `slope(y + a*x) = slope(y) + a` for any a.
Both identities hold in every bootstrap resample too, so the bootstrap CI of k is unchanged
under a constant shift and shifted by exactly a under `y + a*x`.

- PC-1 (positive control, must PASS unchanged): multiply every error in the cell by 10, i.e.
  `y_pos = y + 1` in log10. By the first identity k and its bootstrap CI are exactly unchanged,
  so the C2 verdict is unchanged. Recorded PASS iff the base verdict is True and the PC-1
  verdict is True.
- NC-2 (negative control, must FAIL): multiply every error in the cell by
  (actual_dt_sec/3600), i.e. `y_neg = y + x`. By the second identity k_neg = k_base + 1 exactly
  and CI_neg = CI_base + 1. The recorded base k 0.995 lies in the widened window and the window
  width 0.10 < 1, so k_neg >= 0.945 + 1 = 1.045 + 0.90 > hi: the point cannot stay in the
  window. The recorded base bootstrap CI [0.950, 1.037] (width 0.087 < 1) contains the paper k
  0.99; shifted by exactly 1 it cannot. Hence the full two-sided C2 verdict must flip
  PASS -> FAIL whenever the base verdict passes - guaranteed before the run, for any dataset,
  not fitted to this one. Recorded PASS iff the NC-2 verdict is False.

Control 1 failed because a constant on one satellite (69 of 2,623 pairs) tilts the slope only
in proportion to that subset's leverage; no identity forces it out of a width-0.10 window.
NC-2/PC-1 apply to every pair with an exactly known effect. Controls 2 and 3 remain post hoc.

Outcome of the v3 validating run (`check.py --control`, and the control section of the full
run; identical numbers): base k 0.994602, CI [0.950366, 1.037198], C2 PASS. PC-1: k 0.994602,
CI unchanged, C2 PASS (recorded PASS). NC-2: k 1.994602, CI [1.950366, 2.037198], C2 FAIL
(recorded PASS, i.e. the control flipped by algebraic identity). The v3 post-data control
flips; the original v1 pre-data control 1 did not flip and remains FAIL on record.

## Method deviations to record

- We do not rerun the GMAT sweep (the paper's README: ~10 h on 8 cores with GMAT R2026a). We
  reproduce the analysis from the released sweep outputs. T1/T4/T5 are not attempted.
- Our check reimplements the estimator from the paper's Section 3.8.1. The repository's
  `_style.py` was read to pin details the paper leaves implicit (LRT statistic
  `n ln(RSS_constrained/RSS)` with the intercept profiled out; `A = 10^intercept` at
  Δt = 1 h; generation pooling when a (shell, gen, bucket) cell has fewer than 30 pairs).
  This is an independent reimplementation, not a blind one.
- The satellite-level bootstrap uses our own RNG consumption order, so CI endpoints are not
  expected to match the paper's exactly; the pre-registered check is point-in-paper-CI and
  paper-point-in-our-CI.
- The paper's CIs resample satellites with replacement pooling all of a satellite's pairs; we
  implement the same scheme.
