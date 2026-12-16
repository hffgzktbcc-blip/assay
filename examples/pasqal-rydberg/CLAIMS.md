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

## Honest limits

- The outside Pasqal Cloud run used `EMU_FREE` (Pasqal's free cloud simulator), **not** physical rubidium QPU hardware.
- Inside `ounce-core`, `check.py` uses pure NumPy (`np.linalg.eigh`) rather than `scipy` or `pulser-core` directly.
- This is a 2-atom handshake check, not a full multi-atom QPU benchmark.
