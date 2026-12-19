# Claims under check: the printed 2e^2/h plateau (Zhang et al. 2018, retracted 2021)

Paper: H. Zhang et al., "Quantized Majorana conductance", *Nature* **556**, 74-79 (2018),
doi:10.1038/nature26142. Retracted in *Nature* **591**, E30 (2021), doi:10.1038/s41586-021-03373-x.

Data: Zenodo record [4545577](https://zenodo.org/records/4545577), doi:10.5281/zenodo.4545577,
CC-BY-4.0, `Quantized_Majorana_Conductance.zip`, 183,808,996 bytes, SHA-256
`8c3ad28a6e9bc8cdee61e1c8a9224fdbcd32d473bed2e9afba67b6f7d3cc6b3d`. The archive is not stored in this
repository; `fetch_data.py` downloads it, verifies that hash, and extracts only the files read here.

This checks only the printed conductance plateau. It says nothing about the authors.

## What the paper states

The zero-bias conductance peak of the Majorana device is quantized at 2e^2/h, i.e. the
zero-bias plateau sits at one conductance quantum. Figure 2a is the dI/dV map versus bias and
tunnel gate; Figure 2b its zero-bias cut.

## Unit of the printed column (checked first, before the rule)

`Processed_data/Fig_2a.txt` is headed `V(mV) Tunnel-gate(V) dI/dV(2e^2/h)`. That the column is in
units where **1.0 = 2e^2/h** (not 2.0 = 2e^2/h) is settled by three independent pieces of evidence:

1. The authors' own code (`recalibrate_data.py`) says so: `conductance_original_method` and
   `G_recal` both document "units of 2e^2/h", and multiply by 12906 ohm = h/(2e^2).
2. The data itself: the column spans -0.0003..1.0696 and never approaches 2.0. If 2.0 meant
   2e^2/h, the paper's claimed plateau would require values near 2.0, which do not occur.
3. Reimplementing the original method from `Raw_data/Fig_2a_raw.txt` at V=0 agrees with the
   processed column at V=0 for the 77 shared gates (median |difference| 0.0068; larger only at
   the sharpest peak, where the raw grid is 4.6 uV and the processed grid 2.5 uV).

So the claim "quantized at 2e^2/h" is the statement that the plateau reads **1.0** in this column.

## Pass rule (fixed before the recorded run)

G0(g) = the conductance at the bias grid point nearest 0 mV (after the authors' -58 uV bias
offset), for tunnel gate g. Window: g in [-8.1825, -7.6125] V, the gate range of the paper's
Fig. 2a. Plateau: the gates with G0 >= 0.95. P = mean of G0 over the plateau gates.

**The claim reproduces under a method iff a plateau exists (at least one gate reaches 0.95) and
|P - 1.0| <= 0.02** (2 % of 2e^2/h).

The 0.95 threshold is not ours: the authors' recalibrated-figure notebook marks zero-bias
linecuts with G0 > 0.95 in red, i.e. it is their own plateau mark.

## Controls (fixed with the rule)

- **Positive control**: the paper's original calibration (`G = X/v_ex*12906`, then series
  resistance `Rs_orig = 17800 ohm`, the authors' `conductance_original_method`) must PASS the
  rule. If it does not, the verdict is `could_not_check`, not FAIL: the claim would not be
  testable with this quantity.
- **Negative control**: the same trace with X and Y both multiplied by 0.5 must FAIL the same
  unchanged rule, showing the rule can flip.
- **Retracted-claim check**: the authors' own recalibrated method (`G = |(X,Y)|/v_ex*12906`,
  the lock-in-to-dc mapping `g_num = a g_loc^2 + b g_loc` refitted from their four datasets,
  `Rs = 17152 ohm`) tested against the exact same unchanged rule.

## How the CI gate works

`.github/workflows/tests.yml` runs this example on every push and pull request:

1. `fetch_data.py` downloads the pinned archive and refuses it unless its size, SHA-256 and MD5 match, then extracts only the files read here, each checked against its own SHA-256.
2. `rerun.py --control` runs `check.py --control`: the rule must PASS the original calibration and FAIL the half signal (`FLIP OK`). If it stops flipping, the job fails, because a rule that cannot reject a wrong signal cannot check the claim.
3. `check.py` writes its full output, and `rerun.py --compare` compares it with `expected-out.txt`: non-numeric text must match exactly and numbers must agree to relative 1e-9 (absolute 1e-12 at zero), the same rule as `examples/s42496`.

The gate fails (nonzero exit, red job) when the pinned archive or an extracted file changes (fetch refuses it), when `check.py` changes without refreshing the receipt's pin, when the control stops flipping, or when any line or number drifts beyond that tolerance. Text is strict on purpose: a changed verdict word, a changed calibration value or a renamed line fails it, while last-digit float noise inside the tolerance passes as `SAME VERDICT`. `tests/test_retracted_majorana.py` also feeds the comparison a receipt with a wrong `Rs_orig` and requires it to fail, naming the line and the number.

## Assumptions the paper does not print

- The IV-converter gain A = 9.969e6 V/A and the 10M-setting uncertainty data are the authors'
  `get_setup_parameters` values.
- Lock-in excitation 5.657 uV for Fig_2a, Fig_1b and Extended_Data_Fig_4b; 6.364 uV for
  Unpublished_DeviceA_Tunnel-gate (from `Note_for_raw_data.xlsx`).
- Original series resistance 17800 ohm (same file); recalibrated 17152 ohm (authors' code).
- The mapping fit: our NumPy reimplementation of `lockin_mapping_functions.map_lockin_to_num_deriv`
  (nearest interpolation instead of scipy's interp1d, no lowpass since the window is (0,0),
  same binning and 4-sigma rejection), averaged as their `find_mean_fit` does.
- The -58 uV bias offset (used by the authors' recalibrated notebook).

## Disclosed choices

The rule was written after inspecting the data's units and shape, and before `check.py` produced
`expected-out.txt`. Other statistics were looked at while exploring: the maximum G0 (original
1.078, recalibrated 1.177) and the median over the window (original 0.934, recalibrated 1.003).
The plateau mean was chosen because it matches the flat top of the authors' Fig. 2b; a reader
should weigh that it was chosen after those numbers were seen. The 2 % tolerance and the
controls were fixed by the task, not tuned to any result.

## Not checked

The normal-state normalization G_N, the error bars, the other figures and devices, the
theoretical claim of Majorana modes, and whether any reinterpretation of the data is right.
