# Receipt: Table 2 size dimorphism indices (Gorman et al. 2014, Palmer penguins)

Paper: K. B. Gorman, T. D. Williams, W. R. Fraser, "Ecological Sexual Dimorphism and
Environmental Variability within a Community of Antarctic Penguins (Genus Pygoscelis)",
*PLoS ONE* **9**(3): e90081 (2014), doi:10.1371/journal.pone.0090081.
Rules and data provenance: `CLAIMS.md`.

## Verdict

**The printed Table 2 SDIs are reproduced under the paper's own exclusion.** Under the
rule fixed before the recorded run (not pre-registered; all 12 species x trait SDIs within 0.01, one unit in the last
printed place):

| Reading | n | Within 0.01 | Verdict |
| --- | --- | --- | --- |
| Positive control: sex known, clutch completion Yes | 298 (132 / 54 / 112) | 12/12 | PASS (worst cell 0.0059) |
| Negative control: MALE/FEMALE labels swapped | 298 | 0/12 | FAIL |
| Sensitivity: sex known, no clutch filter | 333 (146 / 68 / 119) | 10/12 | FAIL (both Chinstrap misses) |

Nine of the twelve primary cells are also within the stricter 0.005 rounding interval;
the three outside it are Adélie culmen length (+0.0050), Adélie body mass (+0.0059) and
Chinstrap culmen depth (+0.0054), all shown per-row in `expected-out.txt`. The negative
control flips every sign and fails every cell, so the rule can fail. This is a statement
about the printed Table 2 indices and the released data, not about the authors, the
paper's models, or penguins in general.

## Rerun it

```bash
python3 fetch_data.py     # 53 KB CSV from the pinned palmerpenguins commit, CC0
python3 check.py          # seconds; verifies the input hash first; standard library only
python3 rerun.py          # run and compare with expected-out.txt
python3 rerun.py --control  # the label-swap negative control must flip
```

Pins: `check.py` SHA-256 `a128138db9a4016c87afedfb46adc2e9469ba36eadada7be9871aba2b4ea2cf4`,
`expected-out.txt` SHA-256 `e6afd8f89f302cc4e32fd0d4a028d3ef67242a534688c3a1174093d786eaf6c4`.
Environment of the recorded run: Python 3.9.6, standard library only, macOS arm64.
CI runs `rerun.py --control` and `rerun.py` (fetch, control flip, run, compare with this receipt).
Another platform may move the last printed digit; `rerun.py` compares numbers with
tolerance 1e-9.

No other instrument was used: no emulator run and no chip comparison is claimed here.

## Reading this fairly

- The clutch-completion filter is the paper's stated exclusion, and it is the reading
  under which Chinstrap's SDI count matches the paper exactly (54). Without it, the two
  Chinstrap misses (culmen length and body mass) are the cells that move out of tolerance.
- Three cells sit just outside strict 2 dp rounding (worst +0.0059). A reader who insists
  on the rounding interval would call those three not reproduced to the last digit; the
  receipt shows every cell so that judgement can be remade.
- The printed Adélie (137) and Gentoo (116) SDI counts exceed the counts obtainable from
  the released file (132 and 112). The released data are the 2020 EDI versions of the
  PAL-LTER datasets the paper cites; the drift is disclosed in `CLAIMS.md`, not hidden
  by widening the tolerance.

## Limits

The sex-prediction models and held-out percentages (Table 1), the Table 2 parameter
estimates, the isotope analyses (Tables 3-4), and the primer percentages are not
checked. SDI is a ratio of per-sex means; reproducing it does not validate any model
built on these measurements.
