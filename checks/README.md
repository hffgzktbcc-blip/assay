# Checks

All three checks ask one question: does the same script print the same bytes on two targets? None
tests a number from a paper.

| check | what runs | targets |
|---|---|---|
| `numpy-linalg` | numpy solve, eigvalsh and SVD on a seeded 200x200 matrix | Docker arm64, ounce-core Tier-4 |
| `scipy-opt` | scipy least squares on the Rosenbrock function | Docker arm64, ounce-core Tier-4 |
| `2202.03401-fit` | trapezoid least-squares fit of one XO-3 TESS transit window (864 points, arXiv 2202.03401 follow-up) | Docker arm64, ounce-core Tier-3 and Tier-4 |

**CI:** `numpy-linalg`, `scipy-opt` and `2202.03401-fit` are NOT run in CI - the job has no arm64
ounce-core binary, arm64 rootfs or `machine-check:latest` image. To run one locally, set `binary`
and `rootfs` in its `check.json` and run its script (see "Before you run one").

## Must-fail controls

Every check needs a control that is expected to fail (or to show a rule flip), so a check that
always agrees is not mistaken for evidence. Audit, 21 Dec 2026:

| check | must-fail control | status |
|---|---|---|
| `2202.03401-fit` | `control.py`: a known-wrong input (row 1 flux x 1.01) must make `compare` say NO MATCH; pinned vs pinned must say MATCH; the `input_sha256` fingerprint line is left out of the comparison so only a moved fitted number flips it | added 21 Dec 2026; `tests/test_pass_control.py` runs it in CI (numpy + scipy pinned) |
| `numpy-linalg` | `control.py`: shipped vs shipped must say MATCH; a changed seed (12345 -> 12346) must make `compare` say NO MATCH | added 21 Dec 2026 (#39); `tests/test_numpy_linalg_control.py` runs it |
| `scipy-opt` | `control.py`: shipped vs shipped must say MATCH; a changed Rosenbrock coefficient (10 -> 10.1) must make `compare` say NO MATCH | added 21 Dec 2026 (#40); `tests/test_scipy_opt_control.py` runs it |
| `paper-2605.19850` | NC-2 (every error x dt/1h) flips C2 PASS -> FAIL; PC-1 (every error x10) stays PASS; both v3 post-data algebraic controls in CLAIMS.md v3. Control 1 (v1 pre-data) did not flip and stays FAIL on record; controls 2+3 are post hoc | present (v1 pre-data control failed to flip and stays visible; NC-2/PC-1 added post-data in v3) |
| `paper-2610.19328` | `check.py`: +0.01 d on one HAT-P-18 b timing flips the C2 row to FAIL | present |
| `paper-firas-1996` | `check.py --control`: NC-1 frequency x1.10 moves T outside the window -> FAIL as required; PC-1 intensity x10 leaves T unchanged -> PASS; prints `CONTROL: FLIP OK` | present, runs in CI |
| `paper-karate-2006` | `check.py --control`: NC-1 degree-preserving shuffle leaves the Q window -> FAIL as required; PC-1 relabel leaves Q unchanged -> PASS; prints `CONTROL: FLIP OK` | present, runs in CI |
| `examples/s42496` (and `s42496-v2` by reference) | `rerun.py --control`: 50% numeric change and changed text -> MISMATCH; known-good row -> MATCH | present, run in CI |
| `examples/palmer-penguin-sdi` | `check.py --control`: MALE/FEMALE labels swapped fails the rule -> FLIP OK | present, runs in CI |
| `examples/pasqal-rydberg` | `check.py` and `check_6atom.py`: `control_far` (r = 15.0 um) has verdict=FAIL in the recorded output | present |
| `examples/retracted-majorana` | `check.py --control`: X and Y x0.5 fails the rule -> FLIP OK; `tests/test_retracted_majorana.py` feeds a wrong Rs_orig receipt that must fail | present, run in CI |

## Before you run one

`check.json` holds placeholders. Set `binary` to your ounce-core build and `rootfs` to an arm64
rootfs that has `/usr/bin/python3.12`, numpy and scipy (last run: numpy 1.26.4, scipy 1.11.4). The Docker target needs a local image named
`machine-check:latest` with the same packages; neither the image nor the rootfs is in this repository.

## Data that stays out of git

`2202.03401-fit` reads `fit_window.csv`, which is not stored here. Run
`python3 checks/2202.03401-fit/fetch_input.py` first: it downloads the file from a fixed commit of
[ounce-artifacts](https://github.com/hffgzktbcc-blip/ounce-artifacts) and refuses it unless its
SHA-256 is `cfdf87241e904d4f5f021e98f95b48eff3cd5dbc56e63d039854703ea32db10d`. The runner stops with
a clear message if the file is missing. The earlier ounce-core run archives for this check live in
ounce-artifacts (`papers/2202.03401/2026-12-12/machine-check/`), not here.

**Must-fail control:** `python3 checks/2202.03401-fit/control.py` (needs the fetched input and
host numpy + scipy; CI installs pinned numpy and scipy so the test runs there). It runs
`fit_guest.py` on the pinned input and on a known-wrong copy (row 1 flux x 1.01), writes one
receipt per run, and asks `assay.cli.compare` to judge them: pinned vs pinned must be MATCH and
pinned vs known-wrong must be NO MATCH (`CONTROL: FLIP OK`, exit 0). The comparison leaves out
the `input_sha256` fingerprint line, so it only flips when a fitted number moves, not merely
because the input file changed; a fingerprint-only change must report MATCH and `CONTROL: FLIP
FAILED`, which `tests/test_pass_control.py` tests. It runs the host interpreter, not the docker
or ounce-core targets; the host stdout hash differs from the guest hash (numpy/scipy versions),
so the control compares host runs with each other and makes no science claim.
`tests/test_pass_control.py` runs this control and the pinned-input pass control in the test
suite.

## Last run

Runs with this runner: 14 Dec 2026 (ounce-core Tier-4, an ounce-core 1.0.1 build) for `numpy-linalg` and `scipy-opt`; 17 Dec 2026 (ounce-core Tier-3 and Tier-4, ounce-core 1.1.1 builds) for `2202.03401-fit`. All targets exited 0.

| check | stdout SHA-256 on ounce-core | Docker arm64 |
|---|---|---|
| `numpy-linalg` | `0c3dcb4a658020ce158ec28f4454bf3cea798e2f0df1d3c396bd82a16a94725b` | same hash in the 12 Dec receipt; not rerun on 14 Dec |
| `scipy-opt` | `6a52707fad53bef96e139932fde8611c8113a0812dff909ef9d0ce109de950b2` | same hash in the 12 Dec receipt; not rerun on 14 Dec |
| `2202.03401-fit` | `083340871a22beabac47b7d75a49c7566161ca6b1daeb27cfc0b076d4d668898` | same hash, same bytes, 17 Dec 2026 |

The 17 Dec `2202.03401-fit` run: both targets exited 0 with byte-identical stdout. Under Tier-3 the guest ran 6,455,602,086 instructions and made 22,829 syscalls in 340.5 s; the native Docker arm64 target ran the same script in 2.7 s. The hash matches the 12 Dec machine-check receipt recorded in ounce-artifacts. A second, independent run the same day added Tier-4: a fresh native-jit build at ounce-core HEAD `31b3179813cce9082defc600234f936111872fda` (binary sha256 `acab017284a4c93b7da94b28f94c9d433d9cbd6a20e7c7540cbead82077f03ff`) exited 0 after 6,457,425,257 instructions and 22,814 syscalls in 449 s; its independent Tier-3 leg (the prebuilt v1.1.1 release binary, sha256 `cd28c04e52bf0df9c1ba70edebbaed40a517927ad58da78d093e9b3165df42a3`, exact build commit not verifiable) ran 6,457,407,985 instructions and 22,810 syscalls in 356 s, and the Docker arm64 leg took 4.9 s. All three legs printed the same bytes, `assay compare` over native, Tier-3 and Tier-4 prints MATCH, and the hash equals the 12 Dec receipt. The two Tier-3 legs used different 1.1.1 binaries, so their instruction counts differ (6,455,602,086 vs 6,457,407,985) while the printed bytes agree. Engines share one decoder, so Tier-3/Tier-4 agreement is regression evidence only; the named reference is Docker arm64. The Docker base image was a newer `ubuntu:24.04` than the 12 Dec pin; the guest environment itself comes from the COPY'd rootfs (numpy 1.26.4, scipy 1.11.4), so the recorded hashes do not depend on the base layer. On a host numpy 2.0.2 / scipy 1.13.1, `fit_guest.py` runs and prints a result that differs in the last digits from the 12 Dec native receipt, which is why the comparison is always between targets built from the same rootfs.

Another rootfs or package version can print different bytes. A match is evidence, not proof.

## `paper-2605.19850` (a paper check, not a runner check)

An independent check of the analysis tables in Jankovic (2026), "How long can you trust a Starlink
TLE?", arXiv 2605.19850. It has no `check.json`; it is a plain script. Claims and tolerances were
written before the run: see `paper-2605.19850/CLAIMS.md`.

```
python3 checks/paper-2605.19850/fetch_data.py     # downloads the Zenodo bundle, refuses unless its SHA-256 matches
python3 checks/paper-2605.19850/check.py          # needs numpy, pandas, scipy, pyarrow; ~15 s
```

The released data (13 MB) is **not** in this repository; `data/` is git-ignored. The script prints
the SHA-256 of every input it reads. `check-output.txt` records the full run including the v3
PC-1/NC-2 controls: PASS 11, FAIL 1, could not check 1 of 13. The one FAIL is control 1, the v1
pre-data pre-registered negative control, which did not flip; it is kept on record, not hidden.
NC-2/PC-1 were added in CLAIMS.md revision v3 after the v1/v2 base outputs were inspected (before
the v3 control rerun), using OLS shift identities so NC-2 flips C2 PASS -> FAIL by identity and
PC-1 stays PASS; no pre-data pre-registered negative control flipped, and controls 2 and 3
remain post hoc. Note also that C8b (paper prose pooled CdA figures) is recorded as a discrepancy
not recovered from the release (`check-output.txt`). The GMAT sweep itself is not rerun, so this
tests the paper's statistics on its released output, not its orbit propagation. A match is
evidence, not proof.

**CI:** NOT run in CI - it needs the downloaded Zenodo bundle, which is not stored in this
repository; run the two commands above locally.

## `paper-2610.19328` (a paper check, not a runner check)

An independent check of Tables 4-6 of Wu et al. (2026), "ExoEcho III: a JWST survey for transit
timing variations of 37 exoplanets", arXiv 2610.19328: it refits the authors' released timing tables
under their linear, quadratic and sine models. Claims and tolerances: `paper-2610.19328/CLAIMS.md`.

```
python3 checks/paper-2610.19328/fetch_repo.py     # sparse clone of the authors' TTV/ at a pinned commit (~1.6 GB)
python3 checks/paper-2610.19328/check.py          # needs numpy and scipy; ~10 s
```

The authors' repository is **not** stored here; `repo/` is git-ignored and `fetch_repo.py` refuses
unless HEAD is the pinned commit. `check-output.txt` is the 13 Dec 2026 output, and a rerun on
15 Dec 2026 (numpy 2.0.2, scipy 1.13.1) printed the same bytes. The "All" dataset is `timings1/`,
chosen *after looking* at the data because its row count matches Table 4's N for 34/34 planets
(`timings/` matches 17/34); the `C2_INITIAL` side check reports the `timings/` alternative.
Result: claims C1-C3, C5 and C8 pass and the negative
control passes; C4, C6 and C7 (three sine amplitudes) do not meet the stated rule, because Table 6 quotes
posterior medians and this check reports least-squares optima. They stay as FAIL with the numbers printed; the
check does not say the paper is right or wrong. A match is evidence, not proof.

**CI:** NOT run in CI - it needs the authors' ~1.6 GB sparse clone, which is not stored in this
repository; run the two commands above locally.

## `paper-firas-1996` (a paper check, not a runner check)

A consistency check of the COBE/FIRAS CMB monopole spectrum (Fixsen et al. 1996, ApJ 473, 576;
Fixsen & Mather 2002, ApJ 581, 817): it refits the released 43-point spectrum with a Planck
function and tests the published residual column against its errors. The data column is itself
built from a 2.725 K blackbody, so refitting T is near-circular for C1 - it is not an independent
temperature determination. Claims, tolerances and the disclosed limit: `paper-firas-1996/CLAIMS.md`.

```
python3 checks/paper-firas-1996/fetch_data.py   # downloads the LAMBDA spectrum file, refuses unless its SHA-256 matches
python3 checks/paper-firas-1996/check.py         # standard library only; under 1 s
```

The data (2.4 kB) is **not** stored here; `data/` is git-ignored. Result: C1-C3 PASS,
T = 2.725009 K against the paper's 2.725 K. The controls are exact identities of the fit:
scaling every intensity leaves T unchanged (PC-1 PASS), scaling every frequency by 1.10 moves
T to 2.997509 K (NC-1 FAIL, as required), so `--control` prints FLIP OK. It does not test the
paper's mu/y limits, the dipole or the raw interferograms. A match is evidence, not proof.

**CI:** runs in CI (`.github/workflows/tests.yml`): `fetch_data.py` downloads the pinned file, then
`check.py --control` must flip and `check.py` must exit 0 (its stated rule; not pre-registered).

## `paper-karate-2006` (a paper check, not a runner check)

An independent check of one Table I entry of Newman (2006), "Modularity and community structure
in networks" (PNAS 103, 8577, doi:10.1073/pnas.0601602103), the first computer-science (network
science) check: it reimplements the paper's spectral modularity algorithm (leading eigenvector of
the modularity matrix, Kernighan-Lin style vertex moving, recursive splitting) and runs it on
Zachary's karate club network, where the paper prints Q = 0.419. Claims, the rule and the
controls: `paper-karate-2006/CLAIMS.md`.

```
python3 checks/paper-karate-2006/fetch_data.py   # downloads karate.zip, refuses unless both SHA-256 pins match
python3 checks/paper-karate-2006/check.py         # standard library only; under 1 s
```

The data (4.2 kB) is **not** stored here; `data/` is git-ignored. Result: C1 PASS,
Q = 49/117 = 0.418803 against the paper's 0.419 (rule: |Q - 0.419| <= 0.0005, half a printed
digit). PC-1 relabels the vertices and leaves the exact Q unchanged (delta 0); NC-1 is a seeded,
degree-preserving double-edge shuffle whose Q = 0.289201 leaves the window, so `--control`
prints FLIP OK. The paper's algorithm is a heuristic - the global optimum of this network is
0.4198 in the later literature - so the check reproduces the paper's printed value, not a
maximum. A match is evidence, not proof.

**CI:** runs in CI (`.github/workflows/tests.yml`): `fetch_data.py` downloads the pinned zip, then
`check.py --control` must flip and `check.py` must exit 0 (its stated rule; not pre-registered).
