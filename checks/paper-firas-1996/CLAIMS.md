# Claims under check: the CMB monopole spectrum is a blackbody at 2.725 K (COBE/FIRAS)

Paper: D. J. Fixsen, E. S. Cheng, J. M. Gales, J. C. Mather, R. A. Shafer, E. L. Wright,
"The Cosmic Microwave Background Spectrum from the Full COBE FIRAS Data Set",
*ApJ* **473**, 576 (1996), [doi:10.1086/178173](https://doi.org/10.1086/178173)
(arXiv [astro-ph/9605054](https://arxiv.org/abs/astro-ph/9605054)); and D. J. Fixsen & J. C. Mather,
"The Spectral Results of the Far-Infrared Absolute Spectrophotometer Instrument on COBE",
*ApJ* **581**, 817 (2002), [doi:10.1086/344402](https://doi.org/10.1086/344402).

Data: NASA LAMBDA, `firas_monopole_spec_v1.txt`, 2,388 bytes,
SHA-256 `df793c3dca09ebfa7dbc5aa0ec1951daa8884431bc30eff28a710d7516cf50fa`
([product page](https://lambda.gsfc.nasa.gov/product/cobe/firas_monopole_spect.html)).
It holds the 43-row monopole spectrum of Table 4 of the 1996 paper: wavenumber
(cm^-1), spectrum (MJy/sr), residual (kJy/sr), 1-sigma error (kJy/sr) and the modeled
Galaxy spectrum. It is not stored in this repository; `fetch_data.py` downloads it,
verifies that hash, and `check.py` verifies it again before reading.

## What the paper states

1996 abstract: "The RMS deviations are less than 50 parts per million of the peak of the
CMBR. For the Comptonization and chemical potential we find |y| < 15x10^-6 and
|mu| < 9x10^-5 (95% CL). There are also refinements in the absolute temperature,
2.728 +/- 0.004 K (95% CL)". The 2002 paper gives 2.725 +/- 0.001 K from the same data
with improved calibration.

## Claims

| id | statement | where | rule (stated here; not pre-registered) | paper value | this check |
| --- | --- | --- | --- | --- | --- |
| C1 | the monopole spectrum is a blackbody at 2.725 K | 1996 abstract (2.728 +/- 0.004 K, 95%); 2002 (2.725 +/- 0.001 K) | fit `I = A*B(nu,T)` by weighted least squares over `A, T`; PASS iff `abs(T - 2.725) <= 0.005` K | 2.725 | T = 2.725009 K (+/- 0.000030, 1 sigma), A = 1.00001 |
| C2 | the spectrum is Planckian within the quoted errors | 1996 abstract ("RMS deviations ... less than 50 ppm") | chi2 / dof of that fit <= 2 | 46/40 = 1.15 (their Galactic-model fit) | 45.04 / 41 = 1.099 |
| C3 | the published residual column is consistent with zero | Table 4 | chi2 of col 3 against col 4, per dof <= 2 | - | 45.03 / 43 = 1.047 |

**This rule is not pre-registered.** It arrived in the same commit as the recorded result
(`c1cae8e`), so git cannot show which came first. It describes the rule the check applies, not a
prediction registered before the data was seen.

The 0.005 K tolerance is 5x the 2002 1-sigma value and also covers the 1996 95% value
(2.728). The chi2 threshold is the usual "within a factor 2 of the errors" rule.

## Controls (fixed with the rule)

Both are exact identities of the weighted Planck fit, not luck:
`B(a*nu, a*T) = a^3 * B(nu, T)`, and the free amplitude absorbs any scale factor.

- **PC-1 (positive, must PASS)**: every intensity x 10. The fit must return the same T
  (A grows by 10). Recorded: T 2.725009 -> 2.725009, verdict PASS.
- **NC-1 (negative, must FAIL)**: every frequency x 1.10. The fit must return exactly
  1.10 x T, which leaves the 0.005 K window. Recorded: T 2.725009 -> 2.997509,
  verdict FAIL, as required.

`check.py --control` prints `CONTROL: FLIP OK` and exits 0 only if PC-1 passes and
NC-1 fails.

## Disclosed choices

- The fit is a bare blackbody with free amplitude: no Galactic template and no
  calibration nuisance terms, unlike the paper's own fit (their eq. 3 includes a
  Galactic spectrum `g(nu)` and a temperature offset). Their chi2/dof is quoted above.
- Column 2 of the file is documented as "the sum of a 2.725 K BB spectrum and the
  residual in column 3". C1 is therefore a consistency check of the released
  spectrum product against 2.725 K within the published errors, not an independent
  temperature determination from the raw FIRAS interferograms. What is not circular
  is C2/C3 (the residuals against their errors) and the controls (the fit can move T).
- Constants are CODATA 2018 SI values; the wavenumber is converted with
  `1 cm^-1 = 2.99792458e10 Hz`.

## Not checked

The paper's chemical-potential and Compton limits (they need its Galactic model and
calibration terms), the dipole, the raw interferograms and the calibration/thermometry
uncertainty. A match is evidence, not proof.

## Recorded run

15 Dec 2026, Python 3.9.6, macOS arm64. Full output in `expected-out.txt`:
C1 PASS, C2 PASS, C3 PASS; PC-1 PASS; NC-1 FAIL (the control flipped). The check uses
the standard library only, so the same output is expected on any platform (the test
compares numbers with a 1e-9 relative tolerance).
