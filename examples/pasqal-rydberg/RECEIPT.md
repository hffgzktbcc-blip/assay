# Receipt: Pasqal Fresnel Rydberg Blockade (2-Atom + 6-Atom Chain)

- **Date:** 2026-12-15 (SAST)

## 2-Atom Handshake (4 states)

- **Machine check (`ounce-core` Tier-3 vs native Python):** **MATCH** (byte-for-byte identical output)
  - Guest: `2,989,736,484` instructions, `7,517` syscalls (`python3.12` + `numpy`)
- **Outputs:**
  - `blockade` (`r = 5.0 um`, `V = 8.818 MHz`): `00 = 0.0017`, `01 = 0.4963`, `10 = 0.4963`, `11 = 0.0057` -> **PASS**
  - `control_far` (`r = 15.0 um`, `V = 0.012 MHz`): `00 = 0.0404`, `01 = 0.1606`, `10 = 0.1606`, `11 = 0.6383` -> **FAIL** (negative control flips cleanly)
- **Outside Pasqal Cloud cross-check (`EMU_FREE`, Batch `8f9223cd-13b5-4201-8f32-0773a0d6136a`, 100 shots):**
  - `01 = 40 (40.0%)`, `10 = 60 (60.0%)`, `00 = 0`, `11 = 0`

## 6-Atom Chain (64 states, `400 ns` pulse)

- **Machine check (`ounce-core` Tier-3 vs native Python):** **MATCH** (4-decimal values identical; mirror-symmetric ties at `1e-16`)
  - Guest: `3,006,524,816` instructions, `7,524` syscalls (`python3.12` + `numpy`)
- **Outputs:**
  - `chain_blockade` (`r = 5.5 um`): `P(any_11) = 0.0274` -> **PASS**; top-4: `010101=0.2069`, `101010=0.2069`, `100101=0.1340`, `101001=0.1340`
  - `control_far` (`r = 15.0 um`): `P(any_11) = 0.9967` -> **FAIL** (flips cleanly; `111111=0.5474`)
- **Outside Pasqal Cloud cross-check (`EMU_FREE`, Batch `9e337202-da90-45da-804f-0907d78f2b08`, 200 shots):**
  - `P(any_11) = 0.0450` (`9/200`, **PASS**); top-4: `010101=45 (22.5%)`, `101010=40 (20.0%)`, `101001=26 (13.0%)`, `100101=21 (10.5%)`

## 6-Atom Chain, New Spacings, Rule Fixed Before the Run

- **Date:** 2026-12-26 (UTC)
- **Kind:** classical simulation (NumPy). No quantum hardware and no quantum cloud service.
- **Order:** script and rule committed in `fe4fd40` with no outputs; runs came after. The `5.5 um` and `15.0 um` results were already known when the rule was written. Before that commit the script was run once with the simulator replaced by a stub returning zeros, to check that the code runs.
- **Rule:** `PASS` iff `P(any_11) < 0.4983` (half the free-atom value); see `CLAIMS.md`.
- **Outputs** (`expected-6atom-fixed-out.txt`):
  - `r = 6.0 um`: `P(any_11) = 0.0431` -> **PASS** (predicted PASS, held)
  - `r = 6.5 um`: `P(any_11) = 0.3246` -> **PASS** (predicted PASS, held)
  - `r = 8.0 um`: `P(any_11) = 0.9813` -> **FAIL** (predicted FAIL, held)
  - `r = 9.0 um`: `P(any_11) = 0.9949` -> **FAIL** (predicted FAIL, held)
- **Machine check:** **MATCH**, byte-identical stdout (sha256 `e4993572ca7d66d7cb17e1178df5e40368eea333e0ed031b9ab65375c82d39db`) from:
  - native host Python 3.13.18, NumPy 2.5.3
  - `ounce-core` 1.3.0 Tier-3, AArch64 guest Python 3.12.3, NumPy 1.26.4: `1,805,312,235` instructions, `6,266` syscalls (binary sha256 `daea16f7fc1f46f037d7149135a3a8df7fcff1ca095ef9c535228d704510a7d5`)
  - `qemu-aarch64` 8.2.2 as reference, same guest root
- The three runs share one script, so their agreement is about execution, not about the physics.

## 6-Atom Chain, New Spacings, on Pasqal's Emulator

- **Date:** 2026-12-27 (UTC)
- **Kind:** Pasqal Cloud `EMU_FREE`, a classical simulator. No quantum hardware.
- **Order:** program and comparison rule committed and pushed in `6b9bca1` before the first submission.
- **Result:** 4 of 4 held; 200 shots each. Raw counts: `cloud-6atom-fixed.json`.
  - `inside_6p0`: batch `b8f39679-b21c-47ba-b5e6-68f5d07eb708`
  - `inside_6p5`: batch `03ce67f6-55a2-4c0a-a3df-6fd7b156f453`
  - `outside_8p0`: batch `3b4567bb-f35d-4542-b540-1cf70d921935`
  - `outside_9p0`: batch `0b8ec33b-473c-4370-b451-f30ec32fd068`
- **Software:** `pulser-core 1.10.2`, `pasqal-cloud 0.25.0`, run on the host, not inside `ounce-core` (which has no
  networking). The computed values it is compared with are those of the run above.

## Limits

- `EMU_FREE` is Pasqal's free cloud simulator, not physical Fresnel QPU hardware.
- Inside `ounce-core`, only `numpy` was exercised (`pulser-core` and `scipy` were not installed inside the guest rootfs).
