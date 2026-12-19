# Receipt: the printed 2e^2/h plateau (retracted Majorana paper)

Paper: H. Zhang et al., "Quantized Majorana conductance", *Nature* **556**, 74-79 (2018),
doi:10.1038/nature26142, retracted in *Nature* **591**, E30 (2021), doi:10.1038/s41586-021-03373-x.
Rules and unit evidence: `CLAIMS.md`.

## Verdict

**The printed 2e^2/h plateau is not reproduced by the authors' own recalibration.** Under the
rule fixed before the recorded run, after inspecting the data's units and shape (plateau mean
within 2 % of one quantum, 1.0 = 2e^2/h):

| Method (all from the authors' code) | Plateau gates | P (2e^2/h) | Verdict |
| --- | --- | --- | --- |
| Positive control: original calibration, Rs_orig = 17800 ohm | 34 | 0.9975 | PASS (0.3 % low) |
| Negative control: X and Y x 0.5, original method | 0 | - | FAIL (no gate reaches 0.95) |
| Retracted-claim check: recalibrated, mapping + Rs = 17152 ohm | 44 | 1.0611 | FAIL (6.1 % high) |

The positive control passes, so the claim is checkable with this quantity; the negative control
flips, so the rule can fail; the recalibrated data misses the printed plateau by 6.1 %, three
times the 2 % the rule allows. This is a statement about the printed conductance, not about the
authors and not about Majorana modes.

## Rerun it

```bash
python3 fetch_data.py     # 183 MB from Zenodo 4545577, refused unless SHA-256 matches
python3 check.py          # seconds; verifies every input hash first
python3 rerun.py          # run and compare with expected-out.txt
python3 rerun.py --control  # the negative control must flip
```

Pins: `check.py` SHA-256 `9241a7e19c2b45b4c04f88f3bf829447ca057ac0f938ca968dd922c75caab039`,
`expected-out.txt` SHA-256 `479d9a21f5438a6f83140f7a9cce10c2bddf016787cf4f05f579c0d446d88765`.
Environment of the recorded run: Python 3.9.6, numpy 2.0.2, macOS arm64. Another numpy or
platform may move the last printed digit; `rerun.py` compares numbers with tolerance 1e-9.

No other instrument was used: no emulator run and no chip comparison is claimed here.

## Reading this fairly

- The plateau is the flat top of the zero-bias trace, not its single tallest point. The maximum
  is 1.078 (original) and 1.177 (recalibrated); the median over the window is 0.934 and 1.003.
  The choice of the plateau mean is disclosed in `CLAIMS.md`.
- The 6.1 % shift is our value for this plateau definition; the retraction record's summary
  figure is about 8 %. Different statistics give different shifts; none of them brings the
  recalibrated trace back onto 2e^2/h.
- The mapping coefficients are refitted here (a = 0.087288, b = 0.976903) rather than copied.

## Limits

The normal-state normalization, the error bars, the other figures and devices, and the
theoretical interpretation are not checked. The processed column also does not reproduce
point-for-point from the raw file (different bias grids), so only the V=0 row was compared.
