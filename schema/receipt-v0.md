# Receipt schema v0.1 (committed 2026-12-12)

This is the tiered receipt schema from the old science orchestrator, moved here unchanged below the
line. **[SPEC.md](../SPEC.md) wins wherever the two differ.** No code in this repository reads or
validates a receipt against this schema yet.

## How this differs from SPEC.md

| Topic | SPEC.md (current) | Schema below |
| --- | --- | --- |
| Inputs | Real data required; a paper alone is not enough (owner ruling 1) | Lists `inputs` with hashes and source, but does not require real data |
| Missing information | Verdict defaults to "could not check" (owner ruling 3) | `could_not_check` only "if nothing was checked" or per claim or tier |
| Verdict | One scoped sentence | Per claim: `numbers_reproduced`, `discrepancy_found`, `undetermined`, `could_not_check` |
| Evidence tiers | None | T1 to T5, never merged |
| Versions | A later version never silently edits its predecessor (owner ruling 2) | A changed pass mark makes a new receipt; a retracted one stays public |
| Emulator | Does not import emulator internals | T1 and the machine block name ounce-core; without it, T1 is not reached |

## Where the old receipts are

| Old path in the science orchestrator | Now |
| --- | --- |
| `receipts/2202.03401-*.md` | Not moved. A later public receipt for this paper is in ounce-core, `docs/paper-receipts/2202.03401/` |
| `receipts/2202.03401-fit/<target>-<UTC>.{json,out,err}` | Not moved |
| `receipts/2605.19850-2026-12-13.md` | Not moved |
| `receipts/2610.19328-2026-12-13.md` | Not moved |

"Not moved" means the file exists only in the old private repository, kept as a frozen backup.

Note: `ounce-core`'s old `docs/paper-receipts/` path (including `docs/paper-receipts/2202.03401/`) has since moved under `docs/science/` (`docs/science/paper-receipts/`).

---

A receipt is a map for investigation, not a verdict. It records what was checked, what was
found, and where to dig next. It never says "proof", "proven" or "disproven".

Reviews of v0: Qwen4 Max SIGN OFF; Gemini 4 Argon and Kimi K3.1 Pro CHANGES REQUIRED. Their
items are applied below (split verdicts, per-tier status, observed values and statistics,
rerun command, environment pin, negative control, T1/T5 honesty).

## Identity

| Field | Meaning |
| --- | --- |
| `receipt_id` | stable id, e.g. `2202.03401-2026-12-12` |
| `paper` | title, authors, year, arXiv/DOI/PubMed id, URL |
| `license` | the paper's and each dataset's license |
| `created` | ISO date-time, timezone |
| `agent` | who produced it (model/harness), never a human's name |
| `inputs` | every input file with `path`, `sha256`, `source_url`, `retrieved` |
| `code` | every script with `path`, `sha256` |
| `environment` | OS, arch, python/compiler and library versions **plus a lockfile or image digest** |
| `hardware_reference` | the real chip used, or `none` (then T1 can only be `could_not_check`) |
| `rerun_command` | the exact native and emulated commands, copy-pasteable |

## The claim under test

| Field | Meaning |
| --- | --- |
| `hypothesis` | one sentence, in plain English |
| `null` | the boring "nothing is happening" version |
| `claims[]` | each `{id, statement, where_in_paper, pre_registered_tolerance, paper_value, observed_value, estimand, uncertainty, multiple_testing}` - tolerances written before the run |
| `method_recorded` | what the paper did, in one paragraph |
| `method_deviations[]` | every place our check differs from the paper's method, and why |

## Evidence tiers

Each claim gets a status per tier: `match`, `mismatch`, `undetermined` or `could_not_check`.
Each tier overall is `reached`, `failed`, `not_attempted` or `could_not_check`, with a reason.
They are never merged into one green.

| Tier | `reached` means |
| --- | --- |
| `T1_execution_replay` | the binary ran byte-identically under ounce-core and on real ARM, with compared exit statuses and hashes for every compared output |
| `T2_numerical_reproduction` | the paper's numbers come out of its code and data |
| `T3_robustness` | conclusions survive reasonable method choices (sweep list recorded) |
| `T4_independent_data` | claims agree with data not used in the fit |
| `T5_prospective_prediction` | a pre-registered prediction **met its pre-registered tolerance** on later data |

A failed prediction is `mismatch` / `failed`, never `reached` and never "supported".
"Supported" may only be written for a T5 `match`, with its estimand, uncertainty and
multiple-testing note. Machine Check (T1) and Science Check (T2-T5) stay separate.

## Verdicts

Per claim: `numbers_reproduced`, `discrepancy_found` (with `lead_ids[]`), `undetermined` or
`could_not_check` - each with one sentence of why. No aggregate "green".

## Leads

Every mismatch or surprise becomes a lead, linked to its claim and tier:

```
- id: L3
  claim: C5
  tier: T2
  what: WASP-12 dP/dt claim -30.27 ms/yr vs archive row
  numbers: closest refit -30.41 +/- 1.28 ms/yr at n=147
  where: table3 row WASP-012; ps row Rusznak 2025
  next: refit with archival + TESS times over >10 yr; check apsidal precession
  state: open
```

## Negative control (mandatory)

`negative_control: {perturbation, expected_flip, observed, passed}` - a perturbed input or
known-wrong value must flip MATCH -> MISMATCH. A check whose control does not flip is not a
check.

## Limits

- `not_checked[]`: what this receipt did not check, and why.
- `assumptions[]`: what the verdicts depend on.
- `review`: `none`, `self`, or a named outside reviewer and date.

## Machine block (T1)

`native_command`, `emulated_command`, `engine`, `cpu`, `max_insns`, `instructions`, `syscalls`,
`wall_seconds`, `exit_native`, `exit_emulated`, `stdout_sha256_native`, `stdout_sha256_emulated`,
`stderr_sha256_native`, `stderr_sha256_emulated`, `match`: `true` | `false` | `could_not_check`,
plus `undefined_or_unpredictable[]` for any instruction whose semantics were not settled.

## Rules

1. Pass marks are fixed before the run; changing one creates a new receipt.
2. A timeout or nonzero exit is never a pass.
3. If nothing was checked, the receipt says `could_not_check`, never green.
4. A retracted or corrected receipt stays public, marked as such.
5. The receipt must be rerunnable from its own pins, or it says what is missing.
6. Every compared output has its hash and exit status recorded on both sides.
