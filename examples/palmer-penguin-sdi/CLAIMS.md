# Claims under check: Table 2 size dimorphism indices (Gorman et al. 2014, penguins)

Paper: K. B. Gorman, T. D. Williams and W. R. Fraser, "Ecological Sexual Dimorphism and
Environmental Variability within a Community of Antarctic Penguins (Genus Pygoscelis)",
*PLoS ONE* **9**(3): e90081 (2014), doi:10.1371/journal.pone.0090081. The open-access PDF
read for this check (journals.plos.org printable PDF, 921,086 bytes) has SHA-256
`cc2e8e08db55a110d5e849db35f7665e9c18c0c06cd7fce49dd3007846f3820f`.

Data: `penguins_raw.csv` in the `palmerpenguins` R package (CC0 1.0), file
`inst/extdata/penguins_raw.csv` at commit
`8957207b78d6ccd1b4654a9dd9c9041b657478ab`, 53,098 bytes, SHA-256
`144f623143c9360fd77322a4f86acb06dc198814dbd2669724c63e6457b907bd`.
`fetch_data.py` downloads it from that pinned commit and refuses it unless the size and
SHA-256 match; the file is not stored in this repository. The paper's Data management
section names the underlying PAL-LTER datasets (#219, #220, #221); the package
documentation cites the Environmental Data Initiative re-releases of those datasets
(2020, versions 5-6, doi:10.6073/pasta/98b16d7d563f265cb52372c8ca99e60f and companions).
The released data therefore postdate the 2014 analysis (see Limits).

This is the second-domain check after the space/physics checks and the retracted
Majorana check (#14): a biology (ecology) paper, checked against its own public data.

## What the paper states

Sexual size dimorphism (SSD) was quantified per species with the index of Lovich and
Gibbons: SDI = (mean size of larger sex / mean size of smaller sex) - 1, "arbitrarily
defined as positive when females are larger and negative when males are larger"
(Methods). Table 2 prints the SDI for each species and structural trait, to two decimal
places (males larger in every case here, so all twelve are negative):

| Species | Culmen length | Culmen depth | Flipper length | Body mass |
| --- | --- | --- | --- | --- |
| Adélie | -0.09 | -0.08 | -0.02 | -0.20 |
| Chinstrap | -0.11 | -0.10 | -0.05 | -0.10 |
| Gentoo | -0.08 | -0.10 | -0.04 | -0.17 |

## Analysis set (from the paper's Methods)

The Methods state that some pairs "were excluded from statistical analyses because a
final egg was never observed at the nest" (clutch completion), and that individuals were
monitored until the pair reached clutch completion (two eggs). The raw data carry this
as the `Clutch Completion` column. The primary analysis set is therefore: molecular sex
recorded (`MALE`/`FEMALE`, not `NA`) and `Clutch Completion = Yes`, with missing trait
values excluded per trait. In the released file that set is n = 298 (Adélie 132,
Chinstrap 54, Gentoo 112); every individual in it has all four traits measured.

## Pass rule (fixed before the recorded run)

For each of the 12 species x trait cells, compute the SDI exactly as the paper defines
it from the per-sex means in the primary analysis set.

**The claim reproduces iff all 12 computed SDIs are within 0.01 of the printed Table 2
values** (0.01 is one unit in the last printed place; the values are printed to 2 dp).

## Controls (fixed with the rule)

- **Positive control**: the primary reading above must pass. If it does not, the verdict
  is about the printed table under this reading, not a pass.
- **Negative control**: the same computation with the `MALE`/`FEMALE` labels swapped
  (a known-wrong input) must FAIL the same unchanged rule. Swapping flips every SDI
  sign, so a rule that still passed would be unable to fail.
- **Sensitivity reading (reported, not part of the pass)**: the same SDIs with no
  clutch-completion filter (sex known only, n = 333). This reading is printed in the
  output so a reader can see what the paper's exclusion does.

## Disclosed choices

The rule was written after inspecting the data's columns and the two candidate analysis
sets (with and without the clutch-completion filter), and before `check.py` produced
`expected-out.txt`. The clutch filter is the paper's own stated exclusion, and it is also
the reading under which the Chinstrap SDI sample size matches the paper exactly
(n = 54 in both). The Adélie and Gentoo counts do not match the paper (see Limits), so
the filter choice is not confirmed by those two counts; both readings are shown.
The 0.01 tolerance follows the printed precision (one last-digit unit), as in the
Starlink check's 2 dp tolerance; it was not tuned to any computed value. The number of
cells within the stricter rounding interval (0.005) is also reported in the output.

## Not checked

The sex-prediction logistic models and their held-out classification percentages
(Table 1; the 2/3-random split has no published seed), the parameter estimates and
likelihoods in Table 2, the isotope models (Tables 3-4, PC1 scores), the primer
amplification percentages (not in the morphometric columns), and the AVE rows of
Table 2 as separate claims.

## Limits

- The printed SDI sample sizes are Adélie n = 137, Chinstrap n = 54, Gentoo n = 116.
  The primary set from the released file is 132 / 54 / 112. Chinstrap matches exactly;
  Adélie (5 fewer) and Gentoo (4 fewer) do not. The released data are the 2020 EDI
  versions, six years after the paper, so small version drift in records or coding is
  possible and cannot be resolved from this session.
- SDI is a ratio of two means; this check says nothing about whether the paper's
  models, or any biological interpretation, are right.
