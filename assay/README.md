# The runner

Runs one check on several targets, writes a hashed receipt for each run, and compares them.
Standard library only. Run it from the repository root:

    python3 -m assay.cli run --check <id> --targets native,ounce-core --jobs 2
    python3 -m assay.cli compare --check <id> --targets native,ounce-core
    python3 -m assay.cli list

`list` prints one line per check under `checks/` and `examples/`: name, domain, what it
checks, the verdict its receipt records and the receipt path. It runs nothing, and a
check with no receipt says `no receipt`. See [README.md](../README.md#list-the-checks).

A check is `checks/<id>/check.json` with its script beside it; `--checks-dir` picks another folder
(absolute or relative to the current directory). The checks that ship here are listed in
[checks/README.md](../checks/README.md):

```json
{
  "id": "example",
  "script": "check.py",
  "args": [],
  "inputs": [],
  "targets": {
    "native": {"kind": "native"},
    "ounce-core": {"kind": "ounce-core", "binary": "~/path/to/ounce-core",
                   "rootfs": "~/path/to/arm64-rootfs", "cpu": "tier3", "max_insns": "200000000000"}
  }
}
```

Target kinds: `native` (host interpreter), `docker` (an image you name; optional `build_tag` bakes
the check into a derived image) and `ounce-core`.

## Machine Check is optional

The `ounce-core` target starts the ounce-core binary you name as a separate program. Assay never
imports it, and a check with only `native` or `docker` targets needs no ounce-core at all.

## What a receipt records

Each receipt JSON records the target, its kind and args, the exit status, whether it timed out,
the stdout and stderr hashes, and what ran: the script's SHA-256 (`script_sha256`) and each
input's SHA-256 (`inputs_sha256`). An optional `input_sha256` map in `check.json` pins inputs:
a pinned input whose hash differs is refused before anything runs.

A target that cannot start (a missing binary or interpreter, a failed `docker build`) still gets
a receipt, with `exit` null and `error` saying why. `run` exits 1 when any target failed to
start, timed out or exited non-zero, and 2 for a check or target it cannot find.

`compare` prints `MATCH` only when, for every target, the newest receipt written for exactly that
target ran, exited 0, and recorded the same script hash, the same input hashes and the same
stdout hash. A receipt from before 28 Dec 2026 records no script or input hashes, so `compare`
asks for a rerun instead of matching it. The must-fail controls under `checks/` compare stdout
alone (`check_provenance=False`), because each one changes the script or the input on purpose.

## Limits

- A receipt records what ran, not that the science is right. No result here is proof.
- `compare` does not check that two targets ran the same interpreter or library versions; it
  checks the script, the inputs and the printed output.
- Receipt JSON stores paths relative to `--base`. The captured `.out` and `.err` files are whatever
  the script printed and can contain your directory names: read them before publishing.
