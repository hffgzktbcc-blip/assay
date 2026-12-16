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
`compare` prints `MATCH` only when the newest receipt of every target exited 0 and all stdout
hashes are equal.

## Limits

- A receipt records what ran, not that the science is right. No result here is proof.
- `compare` reads the newest receipt per target. If a run failed to start (for example, the binary
  is missing), no new receipt is written and an older one is read: check that `run` succeeded.
- `compare` does not check that two receipts came from the same script or inputs.
- Receipt JSON stores paths relative to `--base`. The captured `.out` and `.err` files are whatever
  the script printed and can contain your directory names: read them before publishing.
