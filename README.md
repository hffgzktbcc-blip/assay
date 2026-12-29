<p align="center"><img src="assets/assay-banner.svg" alt="assay, part of the Ounce ecosystem with ounce-core and ounce-artifacts" width="100%"></p>

# Assay

[![tests](https://github.com/hffgzktbcc-blip/assay/actions/workflows/tests.yml/badge.svg)](https://github.com/hffgzktbcc-blip/assay/actions/workflows/tests.yml)
[![Safety scans](https://github.com/hffgzktbcc-blip/assay/actions/workflows/trust-scan.yml/badge.svg)](https://github.com/hffgzktbcc-blip/assay/actions/workflows/trust-scan.yml)
[![CodeQL](https://github.com/hffgzktbcc-blip/assay/actions/workflows/codeql.yml/badge.svg)](https://github.com/hffgzktbcc-blip/assay/actions/workflows/codeql.yml)
[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/hffgzktbcc-blip/assay/badge)](https://scorecard.dev/viewer/?uri=github.com/hffgzktbcc-blip/assay)

Assay is a science receipt tool. A paper, thesis, or hypothesis goes in. Its numbers are
checked against real data. An honest, rerunnable receipt comes out — one a scientist can
rerun and use.

It is a sibling product to the ounce-core emulator, with its own identity. It does not
import emulator internals, and it runs on ordinary tools.

**The honest-receipt principle.** A receipt records what was checked, what was not, what
was assumed, and what could change the answer. It keeps failures and near misses visible.
It never calls itself "proof". It is evidence a reader can rerun, not proof of anything.

## Is this safe to run? Check it yourself

Assay is plain Python you can read. It has no install step, no package to download from PyPI, and nothing that runs when you clone it. This section says what each command touches and how to rerun the scans yourself.

### What it touches

| When you run | What it does on your machine |
|---|---|
| `python3 -m unittest discover -s tests` | Runs the tests. Standard library plus `numpy`; no network. |
| `python3 -m assay.cli list` | Reads recorded files and prints them. Runs nothing. |
| `python3 -m assay.cli run --check <id> --targets <file>` | Runs that check's script with `python3 -I` on each target you list. A Docker target builds a small local image from the check's own files and runs it; an `ounce-core` target runs the script inside the emulator. |
| `fetch_*.py` in a check or example | The only scripts that use the network. Each downloads one named public file (Zenodo, NASA LAMBDA, GitHub, a university page) and refuses it unless its sha256 matches the pinned value, or checks out a pinned git commit. |
| `rerun.py` in an example | Runs that example's `check.py` and compares the output with the recorded receipt. |

Results are written inside the repository. The only other places touched are the ones your targets file names: a Docker target with `mount_dir`, or an `ounce-core` target's root folder, gets a copy of the check's files.

### What is checked automatically

| Check | Looks for | When |
|---|---|---|
| Unit tests and the s42496 control | Comparisons that pass good rows and fail changed ones | Every push and pull request |
| gitleaks, full history | Passwords, keys and tokens committed by mistake | Every push, pull request and weekly |
| ClamAV | Known malware signatures in every file | Every push, pull request and weekly |
| pip-audit | Known vulnerabilities in the Python packages the tests install (numpy and scipy) | Every push, pull request and weekly |
| CodeQL | Unsafe patterns in the Python code | Every push, pull request and weekly |
| OpenSSF Scorecard | Repository practices such as pinned actions and branch protection | Every push to main and weekly |

A green badge means these tools found nothing on the last commit they checked. It does not mean a receipt's verdict is right; each receipt says what was and was not checked.

### Run the same checks yourself

```bash
git clone https://github.com/hffgzktbcc-blip/assay && cd assay
gitleaks git -v .                              # secrets in the whole history
freshclam && clamscan -r --infected .          # known malware signatures
pip install pip-audit && pip-audit -r <(printf '%s\n' numpy==2.5.5 scipy==1.18.1)
grep -rln "urllib\|urlopen\|socket" --include=*.py .   # every file that can use the network
```

### Run it with no network

```bash
# Step 1, with the network: put numpy in a folder inside the repository.
docker run --rm -v "$PWD":/src -w /src python:3.12-slim \
  pip install --quiet --target /src/.docker-pip numpy==2.5.5
# Step 2, with networking switched off and the repository read-only: run the tests.
docker run --rm --network none -v "$PWD":/src:ro -w /src \
  -e PYTHONPATH=/src/.docker-pip -e PYTHONDONTWRITEBYTECODE=1 -e HOME=/tmp/assay-tester \
  python:3.12-slim python3 -m unittest discover -s tests
```

The tests pass with no network; a few that need downloaded data skip themselves. `HOME` is set because one test checks that no file mentions your home folder's name, which is `root` inside the container.

## Run the first example

`examples/s42496/` is a real receipt for Table 2 of De Leo & Pontani (2022),
doi 10.1007/s42496-022-00122-9, copied from ounce-core (`docs/paper-receipts/s42496/` at the time;
in `ounce-core`, `docs/paper-receipts/` has since moved under `docs/science/`, to
`docs/science/paper-receipts/`).

It is a **legacy** example. It predates the owner's three rulings — real data required,
receipts are versioned, and "could not check" as the default verdict. So it shows the
mechanics, not the template for a new receipt.

```bash
python3 examples/s42496/rerun.py            # run the check (~13 min on 8 cores), then compare
python3 examples/s42496/rerun.py --compare examples/s42496/expected-out.txt
python3 examples/s42496/rerun.py --verdicts examples/s42496/expected-out.txt  # gate: words exact, numbers bounded (see below)
python3 examples/s42496/rerun.py --control  # known-good row and float tail must pass; 50% change and changed text must fail

python3 -m unittest discover -s tests       # tests; several tests need numpy and skip without it
```

### How the comparison works

The comparison keeps the strict SHA-256 of the whole output as one result. It also
compares line by line:

- Non-numeric text must match exactly.
- Numbers use a fixed relative tolerance of `1e-9` (absolute `1e-12` at zero).

The results are:

- A text difference, or any number beyond the tolerance: **MISMATCH** (exit 1).
- Numbers within the tolerance, with identical text: **SAME VERDICT, NUMERIC TAILS DIFFER**
  (exit 0, with the count).
- Otherwise: **MATCH**.

[SPEC.md](SPEC.md) has the full rule.

### What CI runs

CI runs `examples/s42496/rerun.py --control` first. It must pass: the comparison has to
MATCH a known-good row, report a float tail inside the tolerance as SAME VERDICT (not a
failure), and report MISMATCH for a 50% numeric change and for changed text. A comparison
that can neither pass nor fail is not evidence.

CI then runs `examples/s42496/check.py` for real (about 13 minutes) and gates on
`--verdicts`. The default rerun gates on `--verdicts` too.

`--verdicts` compares every line's words exactly and bounds the numbers. It uses the
strict tolerance everywhere, except `miss(own P)`, which may move within 0.1 km.

That exception is on purpose. That one field moved by up to 76 m between the recorded
macOS arm64 output and a real Linux x86_64 run. So the strict numeric comparison alone
reports MISMATCH anywhere else (audit 2026-12-14, assay M1).

A changed verdict word, a changed line, a changed line count, or a larger numeric change
still fails. `--compare` remains the strict author-platform pin.

Before this, the CI step compared `expected-out.txt` with itself. It could never fail
(audit 2026-12-14, assay M2).

## List the checks

`python3 -m assay.cli list` prints one line per check under `checks/` and
`examples/`: its name, domain, what it checks, the verdict its receipt records, and the
receipt path.

Some of the lines it prints:

```
paper-2605.19850 | paper | How long can you trust a Starlink TLE? | could not check | checks/paper-2605.19850/RECEIPT.md
paper-firas-1996 | paper | the CMB monopole spectrum is a blackbody at 2.725 K (COBE/FIRAS) | match | checks/paper-firas-1996/expected-out.txt
s42496-v2 | example | Table 2 of De Leo & Pontani (2022), doi 10.1007/s42496-022-00122-9 | could not check | examples/s42496-v2/RECEIPT.md
scipy-opt | runner | scipy nonlinear least squares on the guest rootfs: Docker arm64 native vs ounce-core Tier-4. | no receipt
```

It reads recorded files only and runs nothing. `domain` is the kind of check: `runner`
(it has a `check.json`), `paper`, or `example`. The verdict is `match`, `not reproduced` or
`could not check`, read only from an explicit verdict statement in the receipt. A check with
no receipt says `no receipt`; a receipt that states no overall verdict says `no verdict`.
The index never invents one.

The verdict is read from the statement's headline clause, up to the first `;` or a word such as
"but" or "except". A negated positive ("does not match", "fails to reproduce", "cannot be
reproduced", "inconsistent with") is `not reproduced`. A qualified one ("partially reproduced",
"reproduces Table 2, but not Table 3") is `no verdict`, never `match`.

## Further reading

- [CITATION.cff](CITATION.cff) — how to cite Assay; GitHub's "Cite this repository" box reads it.
- [SPEC.md](SPEC.md) — the v0 spec.
- [examples/s42496/RECEIPT.md](examples/s42496/RECEIPT.md) — the receipt itself.
- [schema/receipt-v0.md](schema/receipt-v0.md) — the earlier tiered receipt schema.
  SPEC.md wins where they differ.
