# Claims under check: JWST TTV survey of 37 exoplanets

Paper: Y. Wu et al., "ExoEcho: Exoplanet Ephemerides Change Observations. III. A JWST Survey
for Transit Timing Variations of 37 Exoplanets", arXiv [2610.19328](https://arxiv.org/abs/2610.19328)
(2026), ApJS, CC BY 4.0.

Data and code: the authors' release, Zenodo [10.5281/zenodo.20586450](https://doi.org/10.5281/zenodo.20586450)
(2.74 GB zip, not downloaded) and GitHub `bluecloud135/TTV_JWST_paper` v0.1 (MIT). We pin the
GitHub clone at `paper-2610.19328/repo` (commit HEAD at clone time) and use only `TTV/`.
JWST light curves themselves are in MAST (10.17909/rbtk-qd03), not downloaded.

Paper tables extracted from the arXiv HTML into `paper-tables/` (pinned by sha256):

| File | SHA-256 |
| --- | --- |
| `paper-tables/table4.csv` (34 linear ephemerides) | `41e63f195f461bb71072fa198b8075f255c1a0cd812b9bed4072c17c21315e0f` |
| `paper-tables/table5.csv` (3 quadratic rows) | `45adb5bec07b147ae72dca80ef66ede441e9f1074b78262c1eba891899138077` |
| `paper-tables/table6.csv` (5 sine rows) | `90e5f5a2d94fc6eab55fc4b87afe400b0258b6017156498d00a17f5d4feffbbd` |

`hypothesis`: the ephemerides, period-change and sinusoidal TTV parameters published in
Tables 4-6 come out of the released per-planet timing tables under the paper's stated
linear / quadratic / sine models.

`null`: the published parameters cannot be recovered from the released timing tables with
those models within the tolerances stated below.

## Claims

| id | statement | where | tolerance (stated here; not shown to be pre-registered) | paper value | what we compute |
| --- | --- | --- | --- | --- | --- |
| C1 | sample: 84 JWST transit times of 37 planets | Sec. II, Table 3 | exact | 84 times, 37 planets | count JWST-labelled rows in `TTV/timings/*.csv` |
| C2 | linear ephemerides (t0, P, N) | Table 4 | N exact; t0 and P within max(3 combined sigma, half last printed digit) | 34 rows | weighted least squares of the linear model on each planet's timing table |
| C3 | HATS-6 b long-term trend | Table 5 | value within max(0.5 paper sigma, 0.01 ms/yr) AND Pdot/sigma > 3 AND dBIC > 10 | 230.5 +- 46.8 ms/yr, 4.93 sigma, dBIC 20.83 | quadratic-model fit on HATS-6 b timings |
| C4 | HAT-P-18 b sine amplitude (All) | Table 6 | amplitude within max(0.5 paper sigma, 0.1 s) AND A/sigma > 3 | 92.9 +- 13.7 s, 6.77 sigma | sine-model fit on HAT-P-18 b timings (All) |
| C5 | HAT-P-18 b quadratic is dataset-dependent | Table 5, Sec. IV.4.2 | both values reproduce within C3 tolerance, and they differ | All 81.4 +- 19.5; No ground 168.5 +- 30.9 ms/yr | quadratic fit on both timing configurations |
| C6 | WASP-19 b sine signal is not robust | Table 6, Sec. IV.4.3 | amplitude within max(0.5 sigma, 0.1 s); the "not robust" verdict checked via amplitude vs median timing error | 12.9 +- 3.4 s; paper: not a reliable candidate | sine fit + median timing error of ground-based rows |
| C7 | HD 189733 b sine amplitude (No ground) | Table 6 | amplitude within max(0.5 sigma, 0.1 s) | 2.3 +- 0.4 s | sine fit on the No ground configuration |
| C8 | WASP-121 b: previously claimed positive Pdot inconsistent with new data | Sec. IV.4.6 | qualitative + the number it quotes | read from the paper text when we get there | quadratic fit on WASP-121 b |

**These tolerances are not shown to be pre-registered.** The claims, the tolerances and the
recorded output arrived in this repository together (`0384688`, moved from the earlier private
science orchestrator), so this repository cannot show that the tolerances came first.

Negative control (mandatory): one timing of a reproducing planet perturbed by many sigma;
the corresponding match must flip to mismatch.

## Method deviations to record

- We refit with least squares (scipy) rather than the paper's dynesty nested sampling;
  posteriors therefore differ by method, not only by data. Tolerances above account for that.
- The paper's cumulative formulations (Eqs. 2, 4, 6) are implemented as written in
  `TTV/modelsAdvanced.py`; where our implementation differs it must be listed here before
  any result is interpreted.
- Cycle numbers come from the paper's own t0 and P (Table 4), as in the 2202.03401 receipt.
- The "All" dataset identity (`timings1/`) was chosen *after looking*, not pre-registered:
  `timings1/` matches Table 4's N for 34/34 planets, while the brief's initial `timings/`
  matches only 17/34. The mapping was fixed before any fitting, but it was decided from
  those row counts. It is a dataset-identity correction, not a tolerance change, and no row
  was dropped; `check-output.txt` reports the `timings/` alternative as the C2_INITIAL side
  check (N exact 17/34, full row PASS 16/34) so the difference stays visible.
