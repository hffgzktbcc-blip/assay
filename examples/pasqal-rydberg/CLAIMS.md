# Pasqal Fresnel 2-Atom Rydberg Blockade Check

- **Reference device:** Pasqal `AnalogDevice` (`pulser-core 1.10.2`, `C6 = 865723.02 rad/us * um^6`)
- **Pulse:** `352 ns` constant global Rydberg drive (`Omega = 2 * pi * 1.0 MHz`, detuning `0`)
- **Outside reference:** Pasqal Cloud `EMU_FREE` Batch `8f9223cd-13b5-4201-8f32-0773a0d6136a` (`100` shots)

## Pre-registered rule

A spacing passes the blockade check if and only if:
- `P(11) < 0.02` (double-excitation suppressed), AND
- `P(01) + P(10) > 0.95` (single-excitation entangled pair dominates).

## Cases

1. **Blockade (`r = 5.0 um`, Fresnel minimum spacing):** expected `PASS`.
2. **Negative control (`r = 15.0 um`, outside blockade radius):** expected `FAIL` (atoms decouple and `P(11)` rises above `0.02`, showing the check flips when blockade is broken).

## 6-atom chain: pass rule (not pre-registered)

`check_6atom.py` runs the same pulse on a 6-atom chain (`r = 5.5 um`, expected `PASS`) and a far
control (`r = 15.0 um`, expected `FAIL`). Its rule is: `PASS` iff `P(any_11) < 0.05`, where
`P(any_11)` is the summed probability of every state with at least one adjacent excited pair
(`check_6atom.py` line 54).

**This rule was not pre-registered.** The script, the rule and the recorded result arrived in the
same commit (`5da5ea2`), so git cannot show which came first - the rule may have been written
after seeing the numbers. Treat it as a post-hoc rule that describes what the check did, not as a
prediction made before the run. The 2-atom rule above is the only pre-registered rule in this
example. A fresh, pre-registered rule on new spacings would be needed to test the 6-atom claim.

## 6-atom chain: rule fixed before the run (new spacings)

This is a **classical simulation** (NumPy state-vector evolution). No quantum hardware is used.

**Already known when this rule was written:** the 6-atom results at `r = 5.5 um`
(`P(any_11) = 0.0274`) and `r = 15.0 um` (`0.9967`), including the recorded Pasqal Cloud emulator
run at `5.5 um`, and the 2-atom results at `5.0 um` and `15.0 um`. The four spacings below had not
been simulated when the rule was committed.

**Physics used to choose it.** The blockade radius is `r_b = (C6 / Omega)^(1/6) = 7.187 um`, and the
nearest-neighbour interaction is `V / Omega = (r_b / r)^6`. With no interaction, each atom is
excited with probability `sin^2(Omega T / 2) = 0.9045` under the `400 ns` pulse, which gives
`P_free(any_11) = 0.9967` for 6 atoms.

**Rule** (`check_6atom_fixed.py`): a spacing is `PASS` (blockaded) if and only if
`P(any_11) < 0.5 * P_free` (`0.4983`), that is, the interaction removes more than half of the
free-atom adjacent excitation. The factor one half is a chosen midpoint between full blockade and
no interaction; it is not derived.

| Spacing | `r / r_b` | `V / Omega` | Predicted |
|---|---|---|---|
| `6.0 um` | 0.83 | 2.95 | `PASS` |
| `6.5 um` | 0.90 | 1.83 | `PASS` |
| `8.0 um` | 1.11 | 0.53 | `FAIL` |
| `9.0 um` | 1.25 | 0.26 | `FAIL` |

The claim holds only if all four verdicts are as predicted. A miss is recorded as it is; the rule,
spacings and script are not changed after the run.

**Limits of this rule.** It is looser than the old `P(any_11) < 0.05` threshold and does not test
that threshold. Git shows that the rule was committed before the outputs; it cannot show that
nobody computed these spacings outside git. This is not a public registration.

### Result (added after the run; the rule above is unchanged)

Rule commit: `fe4fd40`. All four predictions held (`expected-6atom-fixed-out.txt`).

| Spacing | `P(any_11)` | Verdict | Predicted | Prediction |
|---|---|---|---|---|
| `6.0 um` | 0.0431 | `PASS` | `PASS` | held |
| `6.5 um` | 0.3246 | `PASS` | `PASS` | held |
| `8.0 um` | 0.9813 | `FAIL` | `FAIL` | held |
| `9.0 um` | 0.9949 | `FAIL` | `FAIL` | held |

Observed after the run, not part of the rule: `6.5 um` is inside the blockade radius but above the
old `0.05` threshold, so that threshold would not have passed there.

This compares a textbook expectation with a simulation of the same model. It says nothing about a
physical device.

## Honest limits

- The outside Pasqal Cloud run used `EMU_FREE` (Pasqal's free cloud simulator), **not** physical rubidium QPU hardware.
- Inside `ounce-core`, `check.py` uses pure NumPy (`np.linalg.eigh`) rather than `scipy` or `pulser-core` directly.
- This is a 2-atom handshake check, not a full multi-atom QPU benchmark.
