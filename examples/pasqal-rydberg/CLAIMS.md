# Pasqal Fresnel 2-Atom Rydberg Blockade Check

- **Reference device:** Pasqal `AnalogDevice` (`pulser-core 1.10.2`, `C6 = 865723.02 rad/us * um^6`)
- **Pulse:** `352 ns` constant global Rydberg drive (`Omega = 2 * pi * 1.0 MHz`, detuning `0`)
- **Outside reference:** Pasqal Cloud `EMU_FREE` Batch `8f9223cd-13b5-4201-8f32-0773a0d6136a` (`100` shots)

## 2-atom rule (stated here; not pre-registered)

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
prediction made before the run. The 2-atom rule above arrived in that same commit, so by the same
test it is not pre-registered either. A rule committed before its run on new spacings is in the next
section.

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

## 6-atom chain: Pasqal's emulator on the fixed spacings (rule fixed before the run)

`EMU_FREE` is a **classical simulator run by Pasqal**. No quantum hardware is used.

**Already known when this rule was written:** our own simulation of the four spacings above (`P(any_11)` = 0.0431,
0.3246, 0.9813 and 0.9949), and Pasqal emulator runs of the same pulse family at `5.5 um` and of the 2-atom case at
`5.0 um`. **Not known:** any emulator result at `6.0`, `6.5`, `8.0` or `9.0 um`.

**Run** (`cloud_6atom_fixed.py`): each spacing once, 200 shots, the same `400 ns` constant global pulse
(`Omega = 2 * pi * 1.0 MHz`, detuning 0) on Pasqal's `AnalogDevice` description.

**Rule:** a spacing holds if and only if both are true:

1. the share of shots with two neighbouring atoms excited is below `0.4983` exactly when the spacing was predicted
   `PASS`, and at or above it when predicted `FAIL`; and
2. that share differs from our computed `P(any_11)` `p` by at most `4 * sqrt(p * (1 - p) / shots)`.

The claim holds only if all four spacings hold. A miss is recorded as it is; the rule, spacings and program's
comparison are not changed after the run.

**Limits of this rule.** Both simulators solve the same physical model, so agreement says that two independent
programs compute it alike, not that a device behaves this way.

### Result (added after the run; the rule above is unchanged)

Rule commit: `6b9bca1`. All four spacings held (counts and batch ids in `cloud-6atom-fixed.json`).

| Spacing | Computed `P(any_11)` | Emulator share, 200 shots | Allowed difference | Verdict | Held |
|---|---|---|---|---|---|
| `6.0 um` | 0.0431 | 0.0400 | 0.0574 | `PASS` | yes |
| `6.5 um` | 0.3246 | 0.3650 | 0.1324 | `PASS` | yes |
| `8.0 um` | 0.9813 | 0.9850 | 0.0383 | `FAIL` | yes |
| `9.0 um` | 0.9949 | 0.9900 | 0.0201 | `FAIL` | yes |
