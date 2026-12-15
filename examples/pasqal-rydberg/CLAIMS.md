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

## Honest limits

- The outside Pasqal Cloud run used `EMU_FREE` (Pasqal's free cloud simulator), **not** physical rubidium QPU hardware.
- Inside `ounce-core`, `check.py` uses pure NumPy (`np.linalg.eigh`) rather than `scipy` or `pulser-core` directly.
- This is a 2-atom handshake check, not a full multi-atom QPU benchmark.
